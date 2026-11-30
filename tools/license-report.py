#!/usr/bin/env python3
"""把 vendor/manifest.json 的许可识别结果导出成一张能直接看的表。

为什么单独做：你要把这些组件拿进真项目里用，"这个能不能商用"比"好不好看"
重要得多。机器识别（LICENSE 文件 → package.json → 人工覆盖）的结果全摊在一页上，
不用一个个仓库去翻。

用法：
    python3 tools/license-report.py            # → docs/许可清单.md
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAN = os.path.join(ROOT, 'vendor', 'manifest.json')
CAT = os.path.join(ROOT, 'catalog.json')
OUT = os.path.join(ROOT, 'docs', '许可清单.md')

CLASS_LABEL = {
    'permissive': '可以直接商用',
    'copyleft': '传染性，慎用',
    'unknown': '需自己确认',
}


def main():
    man = json.load(open(MAN, encoding='utf-8'))['items']
    cat = {i['id']: i for i in json.load(open(CAT, encoding='utf-8'))['items']}
    cats = json.load(open(CAT, encoding='utf-8'))['categories']

    rows = []
    for iid, rec in man.items():
        if rec.get('status') != 'ok' or iid not in cat:
            continue
        rows.append((iid, rec, cat[iid]))

    L = ['# 许可清单', '',
         '> 由 `tools/license-report.py` 从 `vendor/manifest.json` 生成，别手改。',
         '> 识别顺序：LICENSE 文件 → package.json 的 license 字段 → `tools/license-overrides.json` 人工核对。',
         '> **"可以直接商用" 只代表许可允许，不代表我核过它的依赖链。**', '']

    order = {'copyleft': 0, 'unknown': 1, 'permissive': 2}
    by_class = {}
    for r in rows:
        by_class.setdefault(r[1].get('license_class', 'unknown'), []).append(r)

    L.append('| 分类 | 数量 |')
    L.append('| --- | --- |')
    for k in ('permissive', 'copyleft', 'unknown'):
        L.append('| %s | %d |' % (CLASS_LABEL[k], len(by_class.get(k, []))))
    L.append('')

    for k in sorted(by_class, key=lambda x: order.get(x, 3)):
        L.append('## %s（%d）' % (CLASS_LABEL.get(k, k), len(by_class[k])))
        L.append('')
        L.append('| 组件 | 许可 | 类别 | 来源文件 | 说明 |')
        L.append('| --- | --- | --- | --- | --- |')
        for iid, rec, c in sorted(by_class[k], key=lambda r: r[0]):
            note = rec.get('license_note') or c.get('note', '')
            L.append('| `%s` | %s | %s | %s | %s |' % (
                iid, rec.get('license_spdx', '?'),
                cats.get(c['category'], {}).get('name', c['category']),
                rec.get('license_file') or rec.get('license_source') or '—',
                note))
        L.append('')

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('→ %s（%d 个组件）' % (os.path.relpath(OUT, ROOT), len(rows)))
    for k in ('permissive', 'copyleft', 'unknown'):
        if by_class.get(k):
            print('  %-12s %d' % (CLASS_LABEL[k], len(by_class[k])))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
