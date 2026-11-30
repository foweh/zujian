#!/usr/bin/env python3
"""把 vendor/components 里抽好的片段排成一轮投票（k1）。

分组方式：按 HyperUI 的"族"分组（application / marketing / neobrutalism / templates），
因为同一个族内部的风格是统一的 —— 拿营销页的卡片去比应用后台的表格，比的是场景不是设计。
按类目细分投票用 `?round=k1&cat=application` 之外的 `--cat` 不方便，所以这里把族写进 category。

用法：
    python3 tools/gen-snippet-round.py            # → demos/manifest-rk1.json
    python3 tools/gen-snippet-round.py --round k2 --family marketing
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMP = os.path.join(ROOT, 'vendor', 'components')
MANIFEST = os.path.join(COMP, 'manifest.json')
TAGS = os.path.join(COMP, 'tags.json')

FAMILY_NAME = {'application': '应用组件', 'marketing': '营销区块',
               'neobrutalism': '新粗野主义', 'templates': '整页模板'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--round', default='k1')
    ap.add_argument('--family')
    ap.add_argument('--per-cat', type=int, default=0,
                    help='每个(族,类目)最多几个；0=全要')
    args = ap.parse_args()

    if not os.path.isfile(MANIFEST):
        sys.exit('没有 vendor/components/manifest.json —— 先跑 tools/extract-snippets.py')
    items = json.load(open(MANIFEST, encoding='utf-8'))['items']
    tags = {}
    if os.path.isfile(TAGS):
        try:
            tags = json.load(open(TAGS, encoding='utf-8'))
        except ValueError:
            tags = {}
    if args.family:
        items = [i for i in items if i['family'] == args.family]
    if not items:
        sys.exit('没有匹配的片段')

    if args.per_cat:
        seen = {}
        kept = []
        for i in items:
            k = (i['family'], i['category'])
            if seen.get(k, 0) >= args.per_cat:
                continue
            seen[k] = seen.get(k, 0) + 1
            kept.append(i)
        items = kept

    out = []
    for i in sorted(items, key=lambda x: x['id']):
        t = tags.get(i['id']) or {}
        note_bits = [i['categoryName']]
        if t.get('name'):
            note_bits = ['%s · %s' % (t.get('name'), t.get('kind') or ''),
                         '｜'.join(t.get('tags') or [])]
        out.append({
            'id': i['id'],
            'file': os.path.basename(i['file']),
            'url': '/vendor/components/' + i['file'],
            'repo': i['repo'],
            'category': i['family'],
            'categoryName': FAMILY_NAME.get(i['family'], i['family']),
            'license': i['license'],
            'licenseClass': i['licenseClass'],
            'note': ' · '.join(b for b in note_bits if b),
            'commit': i.get('commit', ''),
            'preview': 'snippet',
            'origin': i['file'],
            'glm': t or None,
        })

    path = os.path.join(ROOT, 'demos', 'manifest-r%s.json' % args.round)
    json.dump({'round': args.round, 'files': out}, open(path, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    byfam = {}
    for it in out:
        byfam[it['categoryName']] = byfam.get(it['categoryName'], 0) + 1
    print('%s：%d 个片段 → %s' % (args.round, len(out), os.path.relpath(path, ROOT)))
    for k, v in sorted(byfam.items(), key=lambda kv: -kv[1]):
        print('  %-10s %d' % (k, v))
    return 0


if __name__ == '__main__':
    sys.exit(main())
