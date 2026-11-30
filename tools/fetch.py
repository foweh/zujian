#!/usr/bin/env python3
"""抓取 catalog.json 里的仓库，剪掉不能进仓库的东西，识别许可，写 vendor/manifest.json。

三条硬规矩：
1. 幂等 —— 抓过的不再抓（除非 --force）；断了重跑自动跳过已完成的。
2. 剪裁 —— 图片/视频/大字体/.git/node_modules 全部删掉。仓库是要推 GitHub 的，
   你明确说过图片太占地方。注意 .svg 保留：它常常就是组件本身，而且是代码不是位图。
3. 许可不猜 —— 读真实 LICENSE 文件分类，分类结果写 manifest，catalog 里的 hint 只做参考。

用法：
    python3 tools/fetch.py --dry-run            # 只看会抓什么
    python3 tools/fetch.py --category css-base
    python3 tools/fetch.py --only pico,bulma
    python3 tools/fetch.py --force --only pico  # 重抓
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(ROOT, 'vendor')
MANIFEST = os.path.join(VENDOR, 'manifest.json')

# 镜像前缀。经验（EXP-0009）：这台机器经常是"单连接被限速"而不是带宽不够，
# 所以镜像排第一 —— 实测官方直连 clone 一个小库要 2~3 分钟，走 ghfast.top 十几秒。
MIRRORS = ['https://ghfast.top/', '', 'https://gh-proxy.com/']

PRUNE_DIRS = {'.git', '.github', '.gitlab', 'node_modules', '.yarn', '.circleci',
              '__tests__', 'test', 'tests', 'coverage', '.vscode', '.idea',
              'docs', 'website', 'versions', 'benchmark', 'benchmarks'}
PRUNE_EXT = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif', '.ico', '.bmp', '.tiff',
             '.mp4', '.webm', '.mov', '.avi', '.psd', '.ai', '.sketch', '.fig', '.zip',
             '.tar', '.gz', '.rar', '.7z', '.pdf', '.woff2', '.woff', '.ttf', '.otf', '.eot'}
# 大字体/二进制阈值：剪裁后单文件超过这个就删（代码文件不受限）
BIG_BINARY = 200 * 1024
SMALL_ICON = 24 * 1024          # 小于这个的位图当图标留着（窗口按钮、勾选标记）
SMALL_OK = {'.png', '.gif', '.jpg', '.jpeg', '.ico'}
CODE_EXT = {'.css', '.scss', '.sass', '.less', '.js', '.mjs', '.cjs', '.ts', '.html', '.htm',
            '.svg', '.json', '.md', '.txt', '.vue', '.svelte', '.styl'}
# 对"拿来用"毫无用处、但很占地方的文件
JUNK_RE = re.compile(r'(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb|'
                     r'composer\.lock|Cargo\.lock|llms.*\.txt)$|\.map$', re.I)

APACHE = re.compile(r'apache license|version 2\.0, january 2004', re.I)
MIT = re.compile(r'permission is hereby granted, free of charge', re.I)
ISC = re.compile(r'permission to use, copy, modify, and(/or)? distribute this software', re.I)
BSD = re.compile(r'redistribution and use in source and binary forms', re.I)
CC0 = re.compile(r'cc0 1\.0 universal|creative commons zero', re.I)
UNLICENSE = re.compile(r'this is free and unencumbered software released into the public domain', re.I)
MPL = re.compile(r'mozilla public license', re.I)
OFL = re.compile(r'SIL Open Font License|SIL OPEN FONT LICENSE|Open Font License, Version 1\.1', re.I)
AGPL = re.compile(r'gnu affero general public license', re.I)
LGPL = re.compile(r'gnu lesser general public license', re.I)
GPL = re.compile(r'gnu general public license', re.I)

PERMISSIVE = {'MIT', 'Apache-2.0', 'ISC', 'BSD-2-Clause', 'BSD-3-Clause', '0BSD',
              'CC0-1.0', 'Unlicense', 'MPL-2.0'}
COPYLEFT = {'GPL-2.0', 'GPL-3.0', 'AGPL-3.0', 'LGPL-2.1', 'LGPL-3.0'}


def classify_license(text):
    if not text:
        return 'unknown', 'unknown'
    # GPL 家族只看标题区：GPLv3 正文第 13 节会提到 "Affero"，全文搜索会把 GPL 误判成 AGPL
    # （trianglify 就是这样被误判的）。标题才是身份，正文里的提及不是。
    head = text[:800].upper()
    if 'GNU AFFERO GENERAL PUBLIC LICENSE' in head:
        return 'AGPL-3.0', 'copyleft'
    if 'GNU LESSER GENERAL PUBLIC LICENSE' in head:
        return 'LGPL-3.0', 'copyleft'
    if 'GNU GENERAL PUBLIC LICENSE' in head:
        return 'GPL-3.0', 'copyleft'
    # OFL 必须排在 MIT 前面：OFL 1.1 正文里有 "Permission is hereby granted, free of charge,
    # to any person obtaining a copy of the Font Software" —— 和 MIT 的开头几乎一模一样，
    # 先判 MIT 会把所有 OFL 字体误判成 MIT（霞鹜文楷就是这么被误判的）。
    if OFL.search(text):
        return 'OFL-1.1', 'permissive'
    if MPL.search(text):
        return 'MPL-2.0', 'permissive'
    if APACHE.search(text):
        return 'Apache-2.0', 'permissive'
    if MIT.search(text):
        return 'MIT', 'permissive'
    if UNLICENSE.search(text):
        return 'Unlicense', 'permissive'
    if CC0.search(text):
        return 'CC0-1.0', 'permissive'
    if ISC.search(text):
        return 'ISC', 'permissive'
    if BSD.search(text):
        return 'BSD-3-Clause', 'permissive'
    return 'unknown', 'unknown'


def find_license(d):
    name, text = find_license_root(d)
    if name:
        return name, text
    # monorepo（daisyui、tsparticles）根目录没有 LICENSE，许可在 packages/*/ 里
    best = None
    for dirpath, dirnames, filenames in os.walk(d):
        dirnames[:] = [x for x in dirnames if x not in
                       ('.git', 'node_modules', 'docs', 'website', 'websites')]
        depth = os.path.relpath(dirpath, d).count(os.sep)
        if depth > 3:
            dirnames[:] = []
            continue
        for fn in filenames:
            if fn.lower().startswith(('license', 'licence', 'copying')):
                p = os.path.join(dirpath, fn)
                if os.path.getsize(p) < 200 * 1024:
                    rel = os.path.relpath(p, d)
                    if best is None or len(rel) < len(best):
                        best = rel
    if best:
        try:
            return best, open(os.path.join(d, best), encoding='utf-8', errors='replace').read()
        except OSError:
            return best, ''
    return None, ''


def find_license_root(d):
    for name in os.listdir(d):
        low = name.lower()
        if low.startswith(('license', 'licence', 'copying', 'unlicense')):
            p = os.path.join(d, name)
            if os.path.isfile(p) and os.path.getsize(p) < 200 * 1024:
                try:
                    return name, open(p, encoding='utf-8', errors='replace').read()
                except OSError:
                    return name, ''
    return None, ''


SPDX_CLASS = {
    'MIT': 'permissive', 'Apache-2.0': 'permissive', 'ISC': 'permissive',
    'BSD-2-Clause': 'permissive', 'BSD-3-Clause': 'permissive', '0BSD': 'permissive',
    'CC0-1.0': 'permissive', 'Unlicense': 'permissive', 'MPL-2.0': 'permissive',
    'GPL-2.0': 'copyleft', 'GPL-3.0': 'copyleft', 'AGPL-3.0': 'copyleft',
    'LGPL-3.0': 'copyleft', 'LGPL-2.1': 'copyleft',
}


def license_from_package_json(d):
    """没有 LICENSE 文件时退回 package.json 的 license 字段。

    有些库（zdog、scrollreveal、loaders.css）就是只在 package.json 里写 MIT，
    不看看这里就会误报成 unknown，等于让你为一件明确的事悬着。
    """
    p = os.path.join(d, 'package.json')
    if not os.path.isfile(p):
        return 'unknown', 'unknown'
    try:
        pkg = json.load(open(p, encoding='utf-8'))
    except (ValueError, OSError):
        return 'unknown', 'unknown'
    lic = pkg.get('license')
    if isinstance(lic, dict):
        lic = lic.get('type')
    if isinstance(lic, list):
        lic = lic[0] if lic else None
    if not isinstance(lic, str):
        return 'unknown', 'unknown'
    lic = lic.strip()
    key = lic.replace(' ', '-')
    if key in SPDX_CLASS:
        return key, SPDX_CLASS[key]
    if 'MIT' in lic.upper():
        return 'MIT', 'permissive'
    return lic, 'unknown'


def clone(item, workdir):
    """返回 (url_used, commit) 或抛异常。逐条镜像试，全不通才算失败。"""
    dest = os.path.join(workdir, 'src')
    last = ''
    for prefix in MIRRORS:
        url = '%shttps://github.com/%s.git' % (prefix, item['repo'])
        env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_ASKPASS='/bin/true')
        try:
            r = subprocess.run(['git', 'clone', '--depth', '1', '--single-branch',
                                '--config', 'core.compression=0', url, dest],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               timeout=300, env=env)
        except subprocess.TimeoutExpired:
            last = 'timeout via %s' % (prefix or 'direct')
            shutil.rmtree(dest, ignore_errors=True)
            continue
        if r.returncode == 0:
            sha = subprocess.run(['git', '-C', dest, 'rev-parse', 'HEAD'],
                                 stdout=subprocess.PIPE, timeout=30).stdout.decode().strip()
            return url, sha
        last = r.stderr.decode('utf-8', 'replace').strip().splitlines()[-1:] or ['?']
        last = last[0] if isinstance(last, list) else last
        shutil.rmtree(dest, ignore_errors=True)
    raise RuntimeError(last)


def prune(d):
    """原地剪裁，返回 (删了几个文件, 省了多少字节)。"""
    removed = saved = 0
    for dirpath, dirnames, filenames in os.walk(d, topdown=True):
        rel = os.path.relpath(dirpath, d)
        # 顶层 dist/ 里常放真相，不删；但这些目录整棵都要消失（.git 是整个包里最大的）
        keep = []
        for x in dirnames:
            p = os.path.join(dirpath, x)
            if x in PRUNE_DIRS:
                shutil.rmtree(p, ignore_errors=True)
            else:
                keep.append(x)
        dirnames[:] = keep
        for fn in filenames:
            p = os.path.join(dirpath, fn)
            ext = os.path.splitext(fn)[1].lower()
            try:
                size = os.path.getsize(p)
            except OSError:
                continue
            drop = False
            if JUNK_RE.search(fn):
                drop = True
            elif ext in PRUNE_EXT and ext not in CODE_EXT:
                # 小图标留着：Windows 拟物那几套的窗口按钮就是 1~3KB 的 png，
                # 剪掉就变成一排空白方块。真正占地方的是截图和预览大图。
                drop = not (ext in SMALL_OK and size <= SMALL_ICON)
            elif ext not in CODE_EXT and size > BIG_BINARY:
                drop = True
            if drop:
                try:
                    os.remove(p)
                    removed += 1
                    saved += size
                except OSError:
                    pass
    # 清空目录
    for dirpath, dirnames, filenames in os.walk(d, topdown=False):
        if dirpath != d and not os.listdir(dirpath):
            try:
                os.rmdir(dirpath)
            except OSError:
                pass
    return removed, saved


MAX_ITEM_BYTES = 12 * 1024 * 1024      # 单库上限
MAX_CSS_PER_DIR = 14                   # 同目录同扩展名最多留几个（pico 这种有 300 个换色变体）


def trim_variants(d, item):
    """砍掉换色/换肤的重复变体。

    pico 一个库就 300 个 css（20 种主题 × min/非 min × 条件变体），20MB，
    对「拿一个组件来用」没有任何增益。但也不能一刀切删光：保留名字像该库本身的、
    非压缩的、名字短的，其余删掉。删了多少记进 manifest，别偷偷摸摸。
    """
    by_dir = {}
    for dirpath, dirnames, filenames in os.walk(d):
        for fn in filenames:
            if os.path.splitext(fn)[1].lower() != '.css':
                continue
            by_dir.setdefault(dirpath, []).append(fn)

    dropped = 0
    idtok = item['id'].replace('-', '')
    for dirpath, files in by_dir.items():
        if len(files) <= MAX_CSS_PER_DIR:
            continue

        def prio(fn):
            base = fn.lower()
            score = 0
            if idtok in base.replace('-', '').replace('.', ''):
                score -= 5
            if '.min.' in base:
                score += 2
            score += base.count('-')            # 名字里带连字符的多半是变体
            return (score, len(base), base)

        for fn in sorted(files, key=prio)[MAX_CSS_PER_DIR:]:
            try:
                os.remove(os.path.join(dirpath, fn))
                dropped += 1
            except OSError:
                pass
    return dropped


def trim_to_budget(d, item, budget=MAX_ITEM_BYTES):
    """万一剪完还超预算，砍非代码文件。**代码文件一律不砍** —— 砍掉 css 就等于把这个库废了。"""
    size, _ = du(d)
    if size <= budget:
        return 0, False
    cands = []
    for dirpath, dirnames, filenames in os.walk(d):
        for fn in filenames:
            p = os.path.join(dirpath, fn)
            try:
                cands.append((os.path.getsize(p), p))
            except OSError:
                pass
    cands.sort(reverse=True)
    dropped = 0
    for s, p in cands:
        if size <= budget:
            break
        ext = os.path.splitext(p)[1].lower()
        if ext in CODE_EXT or ext in ('.md', '.txt', '.json'):
            continue                     # 代码和文档不砍
        try:
            os.remove(p)
            size -= s
            dropped += 1
        except OSError:
            pass
    return dropped, size > budget


def entry_hints(d, item):
    """挑出这个库里最像'主样式/主脚本'的文件，给 gen-demos 用。"""
    css, js = [], []
    for dirpath, dirnames, filenames in os.walk(d):
        dirnames[:] = [x for x in dirnames if x not in ('node_modules', 'deps')]
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext not in ('.css', '.js'): 
                continue
            p = os.path.join(dirpath, fn)
            rel = os.path.relpath(p, d)
            try:
                size = os.path.getsize(p)
            except OSError:
                continue
            if size < 300:            # 空壳/占位，没用
                continue
            (css if ext == '.css' else js).append((rel, size, size / max(1, rel.count(os.sep))))

    def rank(cands):
        def key(t):
            rel, size, flat = t
            base = os.path.basename(rel).lower()
            score = 0
            if item['id'].replace('-', '') in base.replace('-', '').replace('.', ''):
                score -= 10
            if base.startswith('style') or base.startswith('main') or base.startswith('index'):
                score -= 3
            if rel.startswith(('dist', 'css', 'src')) and rel.count(os.sep) == 1:
                score -= 2
            if '.min.' in base:
                score += 1
            return (score, -flat)
        return [t[0] for t in sorted(cands, key=key)][:6]

    return rank(css), rank(js)


def du(d):
    total = files = 0
    for dirpath, dirnames, filenames in os.walk(d):
        for fn in filenames:
            p = os.path.join(dirpath, fn)
            try:
                total += os.path.getsize(p)
                files += 1
            except OSError:
                pass
    return total, files


def fetch_one(item, dry_run):
    target = os.path.join(VENDOR, item['id'])
    if dry_run:
        return {'id': item['id'], 'status': 'would-fetch', 'repo': item['repo']}

    work = tempfile.mkdtemp(prefix='zj-', dir=os.path.expanduser('~/.cache'))
    try:
        url, sha = clone(item, work)
        src = os.path.join(work, 'src')
        lic_name, lic_text = find_license(src)
        spdx, lic_class = classify_license(lic_text)
        if spdx == 'unknown':
            spdx, lic_class = license_from_package_json(src)
        ov = load_overrides().get(item['id'])
        lic_note = ''
        if ov:
            spdx, lic_class = ov['spdx'], ov['class']
            lic_note = ov.get('note', '')
            lic_name = lic_name or ov.get('source', '')
        removed, saved = prune(src)
        trimmed = trim_variants(src, item)
        dropped, over = trim_to_budget(src, item)
        trimmed += dropped
        css, js = entry_hints(src, item)
        has_demo = any(os.path.isfile(os.path.join(src, p))
                       for p in ('demo/index.html', 'index.html', 'example.html',
                                 'demo/index.htm', 'index.htm', 'docs/index.html'))
        size, files = du(src)
        shutil.rmtree(target, ignore_errors=True)
        shutil.move(src, target)
        return {
            'id': item['id'], 'repo': item['repo'], 'url_used': url, 'commit': sha,
            'license_spdx': spdx, 'license_class': lic_class, 'license_file': lic_name,
            'license_note': lic_note,
            'license_hint_in_catalog': item.get('license_hint'),
            'catalog_note': item.get('note', ''),
            'preview': item.get('preview', 'uniform'),
            'css_hints': css, 'js_hints': js, 'has_demo_index': has_demo,
            'size': size, 'files': files, 'pruned_files': removed, 'pruned_bytes': saved,
            'trimmed_variants': trimmed,
            'over_budget': over,
            'status': 'ok', 'fetched_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        }
    except Exception as e:
        return {'id': item['id'], 'repo': item['repo'], 'status': 'error',
                'error': str(e)[:300], 'fetched_at': time.strftime('%Y-%m-%dT%H:%M:%S')}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def load_manifest():
    if os.path.exists(MANIFEST):
        try:
            return json.load(open(MANIFEST, encoding='utf-8'))
        except ValueError:
            pass
    return {'items': {}}


def load_overrides():
    p = os.path.join(ROOT, 'tools', 'license-overrides.json')
    if not os.path.isfile(p):
        return {}
    try:
        data = json.load(open(p, encoding='utf-8'))
    except ValueError:
        return {}
    return {k: v for k, v in data.items() if not k.startswith('_')}


def prune_only():
    """不联网，只对已抓的 vendor 目录重跑剪裁。改了剪裁规则（比如新加了 junk 模式）时用它。"""
    man = load_manifest()
    total_before = total_after = 0
    for iid, rec in sorted(man['items'].items()):
        d = os.path.join(VENDOR, iid)
        if rec.get('status') != 'ok' or not os.path.isdir(d):
            continue
        before, _ = du(d)
        removed, saved = prune(d)
        trimmed = trim_variants(d, {'id': iid})
        dropped, over = trim_to_budget(d, {'id': iid})
        after, files = du(d)
        total_before += before
        total_after += after
        if before != after:
            print('  %-18s %6.1fMB → %6.1fMB（删 %d 个文件）' %
                  (iid, before / 1048576.0, after / 1048576.0, removed + trimmed + dropped))
        rec.update(size=after, files=files, pruned_files=removed, pruned_bytes=saved,
                   trimmed_variants=trimmed, over_budget=over)
    man['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
    json.dump(man, open(MANIFEST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('合计 %.1fMB → %.1fMB' % (total_before / 1048576.0, total_after / 1048576.0))
    return 0


def relint():
    """只重跑许可识别（不联网）。改了识别规则以后用它，省得重新下载 81 个仓库。"""
    man = load_manifest()
    overrides = load_overrides()
    changed = 0
    for iid, rec in sorted(man['items'].items()):
        if rec.get('status') != 'ok':
            continue
        path = os.path.join(VENDOR, iid)
        if not os.path.isdir(path):
            continue
        name, text = find_license(path)
        spdx, cls = classify_license(text)
        source = name or 'LICENSE'
        if spdx == 'unknown':
            spdx, cls = license_from_package_json(path)
            source = 'package.json' if spdx != 'unknown' else '未找到'
        ov = overrides.get(iid)
        if ov:
            spdx, cls = ov['spdx'], ov['class']
            source = ov.get('source', '人工核对')
            rec['license_note'] = ov.get('note', '')
        old = rec.get('license_spdx')
        if spdx != old:
            changed += 1
            print('  %-18s %-12s → %-12s (%s)' % (iid, old, spdx, source))
        rec.update(license_spdx=spdx, license_class=cls, license_file=name,
                   license_source=source)
    man['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
    json.dump(man, open(MANIFEST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('许可识别更新 %d 个' % changed)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--category')
    ap.add_argument('--only')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--relint', action='store_true',
                    help='不重新下载，只把已抓的库重新识别一次许可')
    ap.add_argument('--prune-only', action='store_true',
                    help='不重新下载，只对已抓目录重跑剪裁（改了剪裁规则时用）')
    args = ap.parse_args()

    if args.relint:
        return relint()
    if args.prune_only:
        return prune_only()

    cat = json.load(open(os.path.join(ROOT, 'catalog.json'), encoding='utf-8'))
    items = cat['items']
    if args.category:
        items = [i for i in items if i['category'] == args.category]
    if args.only:
        want = set(x.strip() for x in args.only.split(',') if x.strip())
        items = [i for i in items if i['id'] in want]
    if not items:
        print('没有匹配的条目')
        return 1

    man = load_manifest()
    todo, skipped = [], 0
    for it in items:
        done = man['items'].get(it['id'])
        if done and done.get('status') == 'ok' and not args.force \
                and os.path.isdir(os.path.join(VENDOR, it['id'])):
            skipped += 1
            continue
        todo.append(it)

    print('选中 %d 个，已有 %d 个跳过，待抓 %d 个' % (len(items), skipped, len(todo)))
    if not todo:
        return 0
    if args.dry_run:
        for it in todo:
            print('  → %-18s %s' % (it['id'], it['repo']))
        return 0

    os.makedirs(VENDOR, exist_ok=True)
    ok = bad = 0
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        for res in ex.map(lambda i: fetch_one(i, False), todo):
            man['items'][res['id']] = res
            if res['status'] == 'ok':
                ok += 1
                print('  ✓ %-18s %-12s %6.1fKB %4d files  %s' % (
                    res['id'], res['license_spdx'], res['size'] / 1024, res['files'],
                    res['catalog_note'][:28]))
            else:
                bad += 1
                print('  ✗ %-18s %s' % (res['id'], res.get('error', '?')))
            # 每抓完一个就落盘：中断了也不丢进度
            man['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
            json.dump(man, open(MANIFEST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print('\n完成 %d，失败 %d；清单 vendor/manifest.json' % (ok, bad))
    total = sum(v.get('size', 0) for v in man['items'].values() if v.get('status') == 'ok')
    print('vendor 总体积 %.1f MB' % (total / 1024 / 1024))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
