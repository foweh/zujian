#!/usr/bin/env python3
"""抓 Google Fonts 之外的开源中文字体（GitHub 上的独立项目）。

和 fetch-fonts.py 的分工：那个只管 Google Fonts（结构规整、METADATA.pb 里有许可字段）；
这里管散在 GitHub 各处的项目 —— 目录结构、文件名、许可文件位置全不一样，
所以做法是：浅克隆 → 读 LICENSE 判许可 → 只留 .ttf/.otf（每族最多几个字重）→ 其余全删。

体积现实：中文字体一个文件 5~30MB，仓库历史动辄几十 GB（思源黑体 20GB、昭源黑体 24GB），
所以**只做浅克隆**，并且在 catalog 里按预算挑项目 —— 全量下载会把 5G 预算吃光还下不完。

用法：
    python3 tools/fetch-cjk.py --check
    python3 tools/fetch-cjk.py
    python3 tools/fetch-cjk.py --only smiley-sans --force
"""
import argparse
import json
import os
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from fetch import clone, classify_license, find_license, license_from_package_json, du  # noqa: E402

OUT = os.path.join(ROOT, 'vendor-fonts')
MANIFEST = os.path.join(OUT, 'manifest.json')
CATALOG = os.path.join(ROOT, 'tools', 'cjk-catalog.json')
FONT_EXT = ('.ttf', '.otf')


def gh_api(path):
    """调 GitHub API。这台机器 api.github.com 被 SteamTools 劫持到 127.0.0.1（证书是自签的），
    所以用 DoH 拿真 IP 再 --resolve，证书照样验（详见 EXP-0013）。"""
    import subprocess
    ip = None
    try:
        import urllib.request
        with urllib.request.urlopen(
                'https://dns.alidns.com/resolve?name=api.github.com&type=A', timeout=15) as r:
            import json as _j
            for a in _j.loads(r.read().decode())['Answer']:
                if a['type'] == 1:
                    ip = a['data']
                    break
    except Exception:
        pass
    tok = ''
    tf = os.path.expanduser('~/.config/zujian-github-token')
    if os.path.isfile(tf):
        tok = open(tf, encoding='utf-8').read().strip()
    args = ['curl', '-sS', '--max-time', '60']
    if ip:
        args += ['--resolve', 'api.github.com:443:%s' % ip]
    if tok:
        args += ['-H', 'Authorization: token ' + tok]
    args.append('https://api.github.com' + path)
    out = subprocess.run(args, capture_output=True, text=True).stdout
    import json as _j
    try:
        return _j.loads(out)
    except ValueError:
        return {}


def fetch_license_text(repo):
    """不克隆仓库，直接从 raw 取许可原文本（1~30KB），保证"核过"而不是"我记得是 OFL"。"""
    import subprocess
    for name in ('OFL.txt', 'LICENSE', 'LICENSE.md', 'LICENSE.txt', 'LICENCE',
                 'OFL-1.1.txt', 'COPYING', 'LICENSE-OFL'):
        for branch in ('main', 'master'):
            for prefix in ('https://ghfast.top/', 'https://gh-proxy.com/', ''):
                url = '%shttps://raw.githubusercontent.com/%s/%s/%s' % (prefix, repo, branch, name)
                r = subprocess.run(['curl', '-sSL', '--max-time', '30', url],
                                   capture_output=True, text=True)
                body = r.stdout
                if r.returncode == 0 and len(body) > 200 and '404: Not Found' not in body[:80]:
                    return name, body
    return None, ''


def pick_asset(assets, item):
    """从 release 资产里挑一个能拿到字体的：优先单文件 ttf/otf，其次体积合理的 zip。"""
    want = item.get('asset_hint', '')       # 例如 'SC-Normal'
    single = [a for a in assets if a['name'].lower().endswith(FONT_EXT)]
    if single:
        if want:
            hit = [a for a in single if want.lower() in a['name'].lower()]
            if hit:
                return hit[0]
        return sorted(single, key=lambda a: a['size'])[0]
    zips = [a for a in assets if a['name'].lower().endswith('.zip')]
    if not zips:
        return None
    if want:
        hit = [a for a in zips if want.lower() in a['name'].lower()]
        if hit:
            return hit[0]
    return sorted(zips, key=lambda a: a['size'])[0]


def download_asset(asset, dest_dir):
    """下载 release 资产。

    三个源依次试：ghfast / gh-proxy 代理 browser_download_url → api 资产地址（--resolve 直连）。
    实测这台机器直连 release-assets 只有 2~3KB/s（单连接被掐，见 EXP-0009），
    而走 ghfast 代理 github.com 的下载地址能到 100KB/s 以上。
    """
    import subprocess
    out = os.path.join(dest_dir, asset['name'])
    browser = asset.get('browser_download_url')
    if browser:
        for prefix in ('https://ghfast.top/', 'https://gh-proxy.com/', ''):
            args = ['curl', '-sSL', '--max-time', '600', '-o', out,
                    '-w', '%{http_code} %{size_download}', prefix + browser]
            r = subprocess.run(args, capture_output=True, text=True)
            if r.returncode == 0 and os.path.isfile(out) \
                    and os.path.getsize(out) >= asset.get('size', 1):
                return out
    # 兜底：api 资产地址，自己解析 302 并给目标主机做 --resolve（那台也常被 hosts 劫持）
    url = asset.get('url')
    if not url:
        return None
    ip = None
    try:
        import urllib.request
        with urllib.request.urlopen(
                'https://dns.alidns.com/resolve?name=api.github.com&type=A', timeout=15) as r:
            import json as _j
            for a in _j.loads(r.read().decode())['Answer']:
                if a['type'] == 1:
                    ip = a['data']
                    break
    except Exception:
        pass
    tok = ''
    tf = os.path.expanduser('~/.config/zujian-github-token')
    if os.path.isfile(tf):
        tok = open(tf, encoding='utf-8').read().strip()
    args = ['curl', '-sS', '-D', '-', '-o', os.devnull, '--max-time', '60']
    if ip:
        args += ['--resolve', 'api.github.com:443:%s' % ip]
    if tok:
        args += ['-H', 'Authorization: token ' + tok]
    args += ['-H', 'Accept: application/octet-stream', url]
    head = subprocess.run(args, capture_output=True, text=True).stdout
    import re as _re
    m = _re.search(r'[Ll]ocation: (\S+)', head)
    if not m:
        return None
    loc = m.group(1)
    host = loc.split('/')[2]
    try:
        import urllib.request
        with urllib.request.urlopen(
                'https://dns.alidns.com/resolve?name=%s&type=A' % host, timeout=15) as r:
            dip = [_j2['data'] for _j2 in __import__('json').loads(r.read().decode())['Answer']
                   if _j2['type'] == 1][0]
    except Exception:
        dip = None
    args = ['curl', '-sSL', '--max-time', '600', '-o', out]
    if dip:
        args += ['--resolve', '%s:443:%s' % (host, dip)]
    args.append(loc)
    subprocess.run(args, capture_output=True)
    return out if os.path.isfile(out) and os.path.getsize(out) > 50000 else None


def from_release(item, work):
    """仓库里没有字体文件时，从 release 资产里取（smiley-sans、I.Ming 这类都只发 release）。"""
    repo = item['repo']
    rel = gh_api('/repos/%s/releases/latest' % repo)
    assets = rel.get('assets') or []
    if not assets:
        return None, 'release 里没有资产'
    asset = pick_asset(assets, item)
    if not asset:
        return None, 'release 资产里没有字体/压缩包'
    path = download_asset(asset, work)
    if not path:
        return None, '下载 %s 失败' % asset['name']
    src = os.path.join(work, 'src')
    os.makedirs(src, exist_ok=True)
    if path.lower().endswith('.zip'):
        import zipfile
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.lower().endswith(FONT_EXT):
                    with z.open(n) as f, open(os.path.join(src, os.path.basename(n)), 'wb') as o:
                        o.write(f.read())
    elif path.lower().endswith('.tar.gz'):
        import tarfile
        with tarfile.open(path) as t:
            for m in t.getmembers():
                if m.name.lower().endswith(FONT_EXT):
                    f = t.extractfile(m)
                    if f:
                        open(os.path.join(src, os.path.basename(m.name)), 'wb').write(f.read())
    else:
        shutil.copy(path, os.path.join(src, os.path.basename(path)))
    return src, asset['name']


def prune_to_fonts(d, keep=3):
    """只留字体文件和许可/说明；字体文件超过 keep 个就按"常规重优先"挑。

    中文字体一个项目常常 8 个字重 × 3 个地区 × 2 种格式 = 几十个文件，
    投票只看得见字形，留 Regular/Medium/Medium 就够，多了纯占地方。
    """
    fonts = []
    for dirpath, dirnames, filenames in os.walk(d, topdown=True):
        keep_dirs = []
        for x in dirnames:
            if x in ('.git', '.github', 'node_modules', 'docs', 'site', 'preview'):
                shutil.rmtree(os.path.join(dirpath, x), ignore_errors=True)
            else:
                keep_dirs.append(x)
        dirnames[:] = keep_dirs
        for fn in filenames:
            p = os.path.join(dirpath, fn)
            low = fn.lower()
            if low.endswith(FONT_EXT):
                fonts.append((os.path.getsize(p), os.path.relpath(p, d)))
            elif low.startswith(('license', 'licence', 'copying', 'readme', 'ofl')):
                continue
            else:
                try:
                    os.remove(p)
                except OSError:
                    pass

    def priority(item):
        size, rel = item
        base = os.path.basename(rel).lower()
        score = 0
        if 'regular' in base:
            score -= 100
        if 'medium' in base:
            score -= 60
        if 'light' in base:
            score -= 20
        if any(k in base for k in ('bold', 'black', 'heavy', 'thin', 'extralight', 'semibold')):
            score += 40
        if '-sc' in base or 'sc-' in base:
            score -= 10
        score += rel.count(os.sep) * 2
        return (score, rel)

    fonts.sort(key=priority)
    for _, rel in fonts[keep:]:
        try:
            os.remove(os.path.join(d, rel))
        except OSError:
            pass
    for dirpath, dirnames, filenames in os.walk(d, topdown=False):
        if dirpath != d and not os.listdir(dirpath):
            try:
                os.rmdir(dirpath)
            except OSError:
                pass
    return [rel for _, rel in fonts[:keep]]


def load_manifest():
    if os.path.exists(MANIFEST):
        try:
            return json.load(open(MANIFEST, encoding='utf-8'))
        except ValueError:
            pass
    return {'items': {}}


def fetch_one(item, force=False):
    fid = item['id']
    target = os.path.join(OUT, fid)
    man = load_manifest()
    cur = man['items'].get(fid)
    if cur and cur.get('status') == 'ok' and not force and os.path.isdir(target):
        cur.setdefault('id', fid)      # Google Fonts 那一批的 manifest 是用 family 做键的，没 id 字段
        return cur

    work = os.path.join(os.path.expanduser('~/.cache'), 'zjcjk-' + fid)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work, exist_ok=True)
    try:
        lic_name = lic_text = None
        if item.get('asset_only'):
            # 这些仓库的历史动辄 2~8GB，浅克隆也不划算；字体和许可都从 release/raw 单文件取
            src, how = from_release(item, work)
            if not src:
                return {'id': fid, 'status': 'error', 'repo': item['repo'], 'error': how}
            lic_name, lic_text = fetch_license_text(item['repo'])
            spdx, cls = classify_license(lic_text)
            source = lic_name or '未找到'
            sha = url = 'release:%s' % how
        else:
            url, sha = clone({'repo': item['repo'], 'id': fid}, work)
            src = os.path.join(work, 'src')
            name, text = find_license(src)
            spdx, cls = classify_license(text)
            source = name or 'LICENSE'
            if spdx == 'unknown':
                spdx, cls = license_from_package_json(src)
                source = 'package.json' if spdx != 'unknown' else '未找到'
            lic_name = name

        kept = prune_to_fonts(src, item.get('keep', 2))
        if not kept:
            # 仓库里只有源码/构建脚本（smiley-sans、I.Ming、zpix 都这样），改从 release 取
            src2, how = from_release(item, work)
            if not src2:
                return {'id': fid, 'status': 'error', 'repo': item['repo'],
                        'error': '仓库无字体文件；%s' % how}
            src = src2
            kept = prune_to_fonts(src, item.get('keep', 2))
            if not kept:
                return {'id': fid, 'status': 'error', 'repo': item['repo'],
                        'error': 'release 资产 %s 里没解出字体' % how}
        size, files = du(src)
        shutil.rmtree(target, ignore_errors=True)
        shutil.move(src, target)
        if lic_text:
            open(os.path.join(target, 'LICENSE-' + (lic_name or 'raw')), 'w',
                 encoding='utf-8').write(lic_text)
        return {
            'id': fid, 'repo': item['repo'], 'status': 'ok', 'name': item.get('name', fid),
            'license': spdx, 'license_class': cls, 'license_file': source,
            'category': item.get('category', 'CJK'), 'designer': item.get('designer', ''),
            'script': 'cjk', 'files': [os.path.basename(k) for k in kept],
            'size': size, 'files_count': files, 'commit': sha, 'url_used': url,
            'note': item.get('note', ''), 'source_kind': 'github',
            'fetched_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        }
    except Exception as e:
        return {'id': fid, 'status': 'error', 'repo': item['repo'], 'error': str(e)[:300]}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()

    items = json.load(open(CATALOG, encoding='utf-8'))['items']
    if args.only:
        want = {x.strip() for x in args.only.split(',') if x.strip()}
        items = [i for i in items if i['id'] in want]
    if not items:
        sys.exit('没有匹配的条目')

    if args.check:
        import subprocess
        for it in items:
            r = subprocess.run(['git', 'ls-remote', '--exit-code',
                                'https://ghfast.top/https://github.com/%s.git' % it['repo'], 'HEAD'],
                               capture_output=True, timeout=90)
            print('  %s %-18s %s' % ('✓' if r.returncode == 0 else '✗', it['id'], it['repo']))
        return 0

    ok = bad = 0
    for it in items:
        res = fetch_one(it, args.force)
        man = load_manifest()
        man.setdefault('items', {})[res['id']] = res
        man['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
        json.dump(man, open(MANIFEST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        if res.get('status') == 'ok':
            ok += 1
            print('  ✓ %-18s %-11s %6.1fMB  %s' % (
                res['id'], res['license'], res['size'] / 1048576.0,
                ' '.join(res['files'])[:60]))
        else:
            bad += 1
            print('  ✗ %-18s %s' % (res['id'], res.get('error', '?')))
    print('\n完成 %d，失败 %d' % (ok, bad))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
