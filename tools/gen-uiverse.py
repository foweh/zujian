#!/usr/bin/env python3
"""从 uiverse-galaxy（3802 个社区组件，MIT）里等距抽样，生成一轮投票清单。

为什么单独做一轮：这是"大量组件"最扎实的一批 —— 每个文件就是一段
「HTML 结构 + 自带 <style>」，拿到项目里贴上去就能用，不需要装框架。
但 3802 个直接投是投不完的，所以按类别**等距抽样**（不是取前 N 个，
否则全是最早提交的那批，风格会偏）。

用法：
    python3 tools/gen-uiverse.py --per-cat 10
    # → demos/manifest-ru1.json，投票台用 ?round=u1
    #   按类别分开投：?round=u1&cat=Buttons
"""
import argparse
import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, 'vendor', 'uiverse-galaxy')
OUT = os.path.join(ROOT, 'demos', 'manifest-ru1.json')

CAT_NAME = {
    'Buttons': '按钮', 'Cards': '卡片', 'Checkboxes': '复选框', 'Forms': '表单容器',
    'Inputs': '输入框', 'Notifications': '通知提示', 'Patterns': '纹理背景',
    'Radio-buttons': '单选按钮', 'Toggle-switches': '开关', 'Tooltips': '气泡提示',
    'loaders': '加载动画',
}


def sample(files, n):
    """等距抽样：多的时候均匀铺开，少的时候全要。"""
    if len(files) <= n:
        return files
    step = len(files) / float(n)
    return [files[int(i * step)] for i in range(n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-cat', type=int, default=10)
    ap.add_argument('--out', default=OUT)
    args = ap.parse_args()

    items, seen_hash = [], set()
    skipped_remote = 0
    for cat in sorted(os.listdir(BASE)):
        d = os.path.join(BASE, cat)
        if not os.path.isdir(d):
            continue
        files = sorted(f for f in os.listdir(d) if f.endswith('.html'))
        picked = sample(files, args.per_cat)
        for i, fn in enumerate(picked):
            body = open(os.path.join(d, fn), encoding='utf-8', errors='replace').read()
            # 引外链图片的组件跳过：仓库里没有那张图，离线下就是个裂图，
            # 投出来的"不好看"是网络问题不是设计问题。
            if 'src="http' in body or 'url(http' in body or 'srcset=' in body:
                skipped_remote += 1
                continue
            digest = hashlib.md5(body.encode('utf-8')).hexdigest()
            if digest in seen_hash:       # 同一段代码换个文件名又提交过，去掉
                continue
            seen_hash.add(digest)
            slug = os.path.splitext(fn)[0]
            items.append({
                'id': 'uv-%s-%02d' % (cat.lower().replace('-', ''), i),
                'file': fn,
                'url': '/vendor/uiverse-galaxy/%s/%s' % (cat, fn),
                'repo': 'uiverse-io/galaxy',
                'category': cat,
                'categoryName': CAT_NAME.get(cat, cat),
                'license': 'MIT',
                'licenseClass': 'permissive',
                'note': slug.replace('_', ' ')[:60],
                'commit': '',
                'preview': 'fragment',
                'origin': '%s/%s' % (cat, fn),
            })

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    json.dump({'round': 'u1', 'files': items}, open(args.out, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    by_cat = {}
    for it in items:
        by_cat[it['categoryName']] = by_cat.get(it['categoryName'], 0) + 1
    print('抽样 %d 个（去重后），清单 %s' % (len(items), os.path.relpath(args.out, ROOT)))
    if skipped_remote:
        print('另有 %d 个引外链图片被跳过（离线下是裂图，会污染投票）' % skipped_remote)
    for c, n in sorted(by_cat.items(), key=lambda kv: -kv[1]):
        print('  %-8s %d' % (c, n))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
