#!/usr/bin/env python3
"""抓免费 SVG（图标 / 插画 / 纹理 / 加载动画 / 品牌标识）。

和抓组件库的区别：**只留 .svg**。这些仓库动辄几十万行 CSS/JS/字体，
你要的是"画出来的那个东西"，所以除了 svg 和许可文件，别的全删。
一个仓库几万个 svg 也就几 MB —— 但会占 inode，所以默认每个仓库封顶
MAX_SVG 个文件（按路径排序等距抽，避免只拿到 a 开头的）。

许可：复用 fetch.py 的识别逻辑（LICENSE 文件 → package.json → 人工覆盖），
不在白名单的**照样下载但标记**，因为"能不能用"要你看到之后自己决定，不是我替你删掉。

用法：
    python3 tools/fetch-svg.py --check          # 只验证仓库存在
    python3 tools/fetch-svg.py                  # 全抓（幂等）
    python3 tools/fetch-svg.py --only lucide --force
"""
import argparse
import json
import os
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from fetch import (MIRRORS, clone, classify_license, find_license,  # noqa: E402
                   license_from_package_json, load_overrides, du)

CAT = os.path.join(ROOT, 'tools', 'svg-catalog.json')
OUT = os.path.join(ROOT, 'vendor-svg')
MANIFEST = os.path.join(OUT, 'manifest.json')
MAX_SVG = 6000          # 单仓库封顶，控制 inode 和 git 压力


def prune_to_svg(d):
    """只留 .svg + 许可/说明，其余全删。返回 (删了几个, 省了多少字节)。"""
    removed = saved = 0
    keep_names = ('license', 'licence', 'copying', 'notice', 'readme')
    for dirpath, dirnames, filenames in os.walk(d, topdown=True):
        keep = []
        for x in dirnames:
            p = os.path.join(dirpath, x)
            if x in ('.git', '.github', 'node_modules', 'docs', 'site', 'website'):
                shutil.rmtree(p, ignore_errors=True)
            else:
                keep.append(x)
        dirnames[:] = keep
        for fn in filenames:
            p = os.path.join(dirpath, fn)
            low = fn.lower()
            if low.endswith('.svg') or low.startswith(keep_names):
                continue
            try:
                size = os.path.getsize(p)
                os.remove(p)
                removed += 1
                saved += size
            except OSError:
                pass
    for dirpath, dirnames, filenames in os.walk(d, topdown=False):
        if dirpath != d and not os.listdir(dirpath):
            try:
                os.rmdir(dirpath)
            except OSError:
                pass
    return removed, saved


def sample_svgs(d, cap):
    """超过上限时等距抽（不是取前 N 个，否则全是一个字母开头的）。"""
    found = []
    for dirpath, dirnames, filenames in os.walk(d):
        for fn in filenames:
            if fn.lower().endswith('.svg'):
                found.append(os.path.relpath(os.path.join(dirpath, fn), d))
    found.sort()
    if len(found) <= cap:
        return found, 0
    step = len(found) / float(cap)
    keep = {found[int(i * step)] for i in range(cap)}
    dropped = 0
    for rel in found:
        if rel in keep:
            continue
        try:
            os.remove(os.path.join(d, rel))
            dropped += 1
        except OSError:
            pass
    return sorted(keep), dropped


def fetch_one(item, force, dry_run):
    iid = item['id']
    target = os.path.join(OUT, iid)
    man = load_manifest()
    cur = man['items'].get(iid)
    if cur and cur.get('status') == 'ok' and not force and os.path.isdir(target):
        return cur
    if dry_run:
        return {'id': iid, 'status': 'would-fetch', 'repo': item['repo']}

    work = os.path.join(os.path.expanduser('~/.cache'), 'zjsvg-' + iid)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work, exist_ok=True)
    try:
        url, sha = clone({'repo': item['repo'], 'id': iid}, work)
        src = os.path.join(work, 'src')
        name, text = find_license(src)
        spdx, cls = classify_license(text)
        source = name or 'LICENSE'
        if spdx == 'unknown':
            spdx, cls = license_from_package_json(src)
            source = 'package.json' if spdx != 'unknown' else '未找到'
        ov = load_overrides().get(iid)
        note = ''
        if ov:
            spdx, cls = ov['spdx'], ov['class']
            source = ov.get('source', '人工核对')
            note = ov.get('note', '')

        removed, saved = prune_to_svg(src)
        svgs, dropped = sample_svgs(src, MAX_SVG)
        size, files = du(src)
        shutil.rmtree(target, ignore_errors=True)
        shutil.move(src, target)
        return {
            'id': iid, 'repo': item['repo'], 'kind': item['kind'],
            'catalog_note': item.get('note', ''), 'commit': sha, 'url_used': url,
            'license_spdx': spdx, 'license_class': cls, 'license_file': source,
            'license_note': note,
            'svg_count': len(svgs), 'svg_dropped': dropped,
            'pruned_files': removed, 'pruned_bytes': saved,
            'size': size, 'files': files,
            'status': 'ok', 'fetched_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        }
    except Exception as e:
        return {'id': iid, 'repo': item['repo'], 'status': 'error',
                'error': str(e)[:300]}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def load_manifest():
    if os.path.exists(MANIFEST):
        try:
            return json.load(open(MANIFEST, encoding='utf-8'))
        except ValueError:
            pass
    return {'items': {}}


def main():
    global MAX_SVG
    ap = argparse.ArgumentParser()
    ap.add_argument('--only')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--cap', type=int, default=MAX_SVG)
    args = ap.parse_args()
    MAX_SVG = args.cap

    cat = json.load(open(CAT, encoding='utf-8'))['items']
    if args.only:
        want = {x.strip() for x in args.only.split(',') if x.strip()}
        cat = [i for i in cat if i['id'] in want]
    if not cat:
        sys.exit('没有匹配的条目')

    os.makedirs(OUT, exist_ok=True)
    man = load_manifest()
    man.setdefault('items', {})
    ok = bad = 0
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        for res in ex.map(lambda i: fetch_one(i, args.force, args.dry_run or args.check), cat):
            if args.dry_run or args.check:
                print('  · %-16s %s' % (res['id'], res.get('status')))
                continue
            man['items'][res['id']] = res
            if res.get('status') == 'ok':
                ok += 1
                print('  ✓ %-16s %-4s %-11s %5d svg  %6.1fMB  %s' % (
                    res['id'], res['kind'][:4], res['license_spdx'],
                    res['svg_count'], res['size'] / 1048576.0, res['catalog_note'][:26]))
            else:
                bad += 1
                print('  ✗ %-16s %s' % (res['id'], res.get('error', '?')))
            man['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
            json.dump(man, open(MANIFEST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    if args.dry_run or args.check:
        return 0
    total = sum(v.get('size', 0) for v in man['items'].values() if v.get('status') == 'ok')
    n = sum(v.get('svg_count', 0) for v in man['items'].values() if v.get('status') == 'ok')
    print('\n完成 %d，失败 %d；共 %d 个 svg，%.1fMB' % (ok, bad, n, total / 1048576.0))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
