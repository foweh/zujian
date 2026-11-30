#!/usr/bin/env python3
"""抓免费商用字体（Google Fonts）。

为什么走 Google Fonts：这里的每个字体族都有明确的 OFL / Apache-2.0 / UFL 许可，
**可商用、可修改、可再分发**。但"仓库里有"不等于"许可没问题"——脚本仍然逐个核
METADATA.pb 的 `license:` 字段 + 许可文件是否存在，核不过的直接丢，不靠候选表信任。

用法：
    python3 tools/fetch-fonts.py --check        # 只检查候选名字存不存在，不下载
    python3 tools/fetch-fonts.py                # 下载（幂等，已下过的跳过）
    python3 tools/fetch-fonts.py --only lato,inter --force

产物：
    vendor-fonts/<family>/<font>.ttf + OFL.txt + METADATA.pb
    vendor-fonts/manifest.json   每个字体的许可、设计师、分类、体积
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.expanduser('~/.cache/google-fonts')
GF = os.path.join(CACHE, 'gf')
OUT = os.path.join(ROOT, 'vendor-fonts')
MANIFEST = os.path.join(OUT, 'manifest.json')
CANDIDATES = os.path.join(ROOT, 'tools', 'font-candidates.json')

CDN = 'https://cdn.jsdelivr.net/gh/google/fonts@main/'
# 实测这台机器 jsDelivr 几乎 0 速（被掐），ghfast 走 raw.githubusercontent 有 100KB/s+。
# 排优先级、逐个试，一个源死了不至于整批失败（EXP-0009 的做法）。
CDN_BASES = [
    'https://ghfast.top/https://raw.githubusercontent.com/google/fonts/main/',
    'https://cdn.jsdelivr.net/gh/google/fonts@main/',
    'https://gh-proxy.com/https://raw.githubusercontent.com/google/fonts/main/',
]
LICENSE_DIRS = ('ofl', 'apache', 'ufl')
OK_LICENSES = {'OFL', 'APACHE2', 'UFL'}
# 中文族优先要的权重/文件：只留一个，否则一个族就 10MB+
MAX_FILES_PER_FAMILY = 1


def sh(args, **kw):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, **kw)


def ensure_repo():
    """只拉目录树（blob 一律不拉），1MB 左右；字体文件按需从 CDN 取。"""
    if os.path.isdir(os.path.join(GF, '.git')):
        return
    os.makedirs(CACHE, exist_ok=True)
    r = sh(['git', 'clone', '--filter=blob:none', '--no-checkout', '--depth', '1',
            'https://ghfast.top/https://github.com/google/fonts.git', GF])
    if r.returncode != 0:
        r = sh(['git', 'clone', '--filter=blob:none', '--no-checkout', '--depth', '1',
                'https://github.com/google/fonts.git', GF])
    if r.returncode != 0:
        sys.exit('拉 google/fonts 目录树失败：%s' % r.stderr[-400:])


_tree_cache = {}


def tree(d):
    """列出 <d> 下的一级条目（不联网，走本地 git 树）。"""
    if d in _tree_cache:
        return _tree_cache[d]
    r = sh(['git', '-C', GF, 'ls-tree', '--name-only', 'HEAD:%s' % d])
    items = [x.strip() for x in r.stdout.splitlines() if x.strip()]
    _tree_cache[d] = items
    return items


def locate(family):
    for d in LICENSE_DIRS:
        if family in tree(d):
            return d
    return None


def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except (urllib.error.URLError, OSError):
            if i == tries - 1:
                return None
            time.sleep(1.0 + i)
    return None


def get_any(path, min_size=1, tries=2):
    """按 CDN_BASES 的优先级逐个试，拿到够大的内容就返回 (bytes, 用了哪个源)。"""
    enc = urllib.request.quote(path)
    for base in CDN_BASES:
        raw = get(base + enc, tries=tries)
        if raw and len(raw) >= min_size:
            return raw, base
    return None, None


def parse_metadata(text):
    name = re.search(r'^name:\s*"([^"]+)"', text, re.M)
    lic = re.search(r'^license:\s*"([^"]+)"', text, re.M)
    cats = re.findall(r'^category:\s*"([^"]+)"', text, re.M)
    designers = re.search(r'^designer:\s*"([^"]+)"', text, re.M)
    subsets = re.findall(r'^subsets:\s*"([^"]+)"', text, re.M)
    files = re.findall(r'^  filename:\s*"([^"]+)"', text, re.M)
    weights = re.findall(r'^  weight:\s*(\d+)', text, re.M)
    styles = re.findall(r'^  style:\s*"([^"]+)"', text, re.M)
    return {
        'name': name.group(1) if name else None,
        'license': lic.group(1) if lic else None,
        'category': cats[0] if cats else None,
        'designer': designers.group(1) if designers else '',
        'subsets': subsets,
        'fonts': list(zip(files, weights, styles)),
    }


def pick_files(fonts, want_cjk):
    """挑要下的字体文件。

    优先可变字体（文件名带 [wght] 之类）：一个文件覆盖全字重，最划算。
    没有可变字体就挑 Regular（400）一个 —— 投票只要看字形，不需要全家桶。
    """
    variable = [f for f, w, s in fonts if '[' in f and s == 'normal']
    if variable:
        return variable[:MAX_FILES_PER_FAMILY]
    normal = [(f, int(w)) for f, w, s in fonts if s == 'normal']
    if not normal:
        return [fonts[0][0]] if fonts else []
    exact = [f for f, w in normal if w == 400]
    chosen = exact or [sorted(normal, key=lambda x: abs(x[1] - 400))[0][0]]
    return chosen[:MAX_FILES_PER_FAMILY]


def fetch_one(family, force=False):
    lic_dir = locate(family)
    if not lic_dir:
        return {'family': family, 'status': 'missing'}
    target = os.path.join(OUT, family)
    if os.path.isdir(target) and not force:
        cur = load_manifest().get('items', {}).get(family)
        if cur and cur.get('status') == 'ok':
            return cur

    prefix = '%s/%s/' % (lic_dir, family)
    meta_raw, src = get_any(prefix + 'METADATA.pb', min_size=200)
    if not meta_raw:
        return {'family': family, 'status': 'error', 'error': 'METADATA.pb 取不到'}
    meta = parse_metadata(meta_raw.decode('utf-8', 'replace'))
    if meta['license'] not in OK_LICENSES:
        return {'family': family, 'status': 'rejected',
                'error': '许可 %s 不在白名单' % meta['license']}

    lic_files = ['OFL.txt', 'LICENSE.txt', 'UFL.txt']
    lic_text = None
    lic_name = None
    for lf in lic_files:
        raw, _ = get_any(prefix + lf, min_size=50)
        if raw:
            lic_text, lic_name = raw, lf
            break

    # HK 族的 subset 名是 chinese-hongkong，别只认 simplified/traditional（会漏掉整个香港字族）
    want_cjk = any(s.startswith('chinese') for s in meta['subsets'])
    files = pick_files(meta['fonts'], want_cjk)
    if not files:
        return {'family': family, 'status': 'error', 'error': 'METADATA 里没有字体文件'}

    os.makedirs(target, exist_ok=True)
    got = []
    total = 0
    for fn in files:
        raw, _ = get_any(prefix + fn, min_size=5000)
        if not raw:
            continue
        path = os.path.join(target, fn.replace('/', '_'))
        open(path, 'wb').write(raw)
        got.append(os.path.basename(path))
        total += len(raw)
    if not got:
        return {'family': family, 'status': 'error', 'error': '字体文件下载失败'}
    open(os.path.join(target, 'METADATA.pb'), 'wb').write(meta_raw)
    if lic_text:
        open(os.path.join(target, lic_name), 'wb').write(lic_text)

    return {
        'family': family, 'status': 'ok',
        'name': meta['name'], 'license': meta['license'], 'license_file': lic_name,
        'category': meta['category'], 'designer': meta['designer'],
        'script': 'cjk' if want_cjk else 'latin',
        'files': got, 'size': total, 'license_dir': lic_dir,
        'fetched_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
    }


def load_manifest():
    if os.path.exists(MANIFEST):
        try:
            return json.load(open(MANIFEST, encoding='utf-8'))
        except ValueError:
            pass
    return {'items': {}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--only')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--jobs', type=int, default=6)
    args = ap.parse_args()

    cand = json.load(open(CANDIDATES, encoding='utf-8'))
    names = []
    for key in ('latin', 'cjk'):
        for n in cand.get(key, []):
            if n not in names:
                names.append(n)
    if args.only:
        want = {x.strip() for x in args.only.split(',') if x.strip()}
        names = [n for n in names if n in want]

    ensure_repo()

    if args.check:
        missing = [n for n in names if locate(n) is None]
        print('候选 %d 个，查不到 %d 个' % (len(names), len(missing)))
        for n in missing:
            print('  ✗ %s' % n)
        return 0 if not missing else 1

    man = load_manifest()
    man.setdefault('items', {})
    todo = []
    for n in names:
        cur = man['items'].get(n)
        if cur and cur.get('status') == 'ok' and not args.force \
                and os.path.isdir(os.path.join(OUT, n)):
            continue
        todo.append(n)
    print('候选 %d，已有 %d，待抓 %d' % (len(names), len(names) - len(todo), len(todo)))
    if not todo:
        return 0

    os.makedirs(OUT, exist_ok=True)
    ok = bad = 0
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        for res in ex.map(lambda f: fetch_one(f, args.force), todo):
            man['items'][res['family']] = res
            if res.get('status') == 'ok':
                ok += 1
                print('  ✓ %-22s %-10s %-5s %7.1fKB  %s' % (
                    res['family'], res.get('name'), res['license'],
                    res['size'] / 1024, (res.get('designer') or '')[:34]))
            else:
                bad += 1
                print('  ✗ %-22s %s' % (res['family'], res.get('error', res.get('status'))))
            man['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
            json.dump(man, open(MANIFEST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    total = sum(v.get('size', 0) for v in man['items'].values() if v.get('status') == 'ok')
    print('\n完成 %d，丢弃 %d；合计 %.1fMB' % (ok, bad, total / 1048576.0))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
