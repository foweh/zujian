#!/usr/bin/env python3
"""把 GLM 写的说明（tools/tags.json）合进各轮投票清单的 note 字段。

单独一步而不是塞进生成的脚本里：GLM 是"随时后台补"的，补到一半也不该
让已经生成好的 demo 清单变脏。重跑这个脚本就是把最新标注同步过来，幂等。

用法：
    python3 tools/apply-tags.py
    python3 tools/apply-tags.py --dry-run
"""
import argparse
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAGS = os.path.join(ROOT, 'tools', 'tags.json')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    if not os.path.exists(TAGS):
        sys.exit('还没有 tools/tags.json —— 先跑 tools/glm-tag.py')
    tags = json.load(open(TAGS, encoding='utf-8'))

    changed = total = 0
    for path in sorted(glob.glob(os.path.join(ROOT, 'demos', 'manifest-r*.json'))):
        man = json.load(open(path, encoding='utf-8'))
        hit = 0
        for it in man.get('files', []):
            rec = tags.get(it['id'])
            if not rec and '-' in it['id']:
                # 配色交叉轮的 id 是 `<字体>-<配色>`，标注按字体存，去掉后缀再找一次
                rec = tags.get(it['id'].rsplit('-', 1)[0])
            if not rec:
                continue
            bits = [rec['desc']]
            if rec.get('tags'):
                bits.append(' '.join('#' + t for t in rec['tags']))
            gl = ' · '.join(bits[:2])
            # 幂等：第一次跑时把原始 note 存进 baseNote，之后永远从 baseNote 重建，
            # 否则每跑一次就套一层括号（上一版就这么把说明套成"说明（说明（…））"的）。
            if 'baseNote' not in it:
                it['baseNote'] = it.get('note', '')
            base = it['baseNote']
            it['note'] = ('%s（%s）' % (gl, base)) if base else gl
            hit += 1
        total += len(man.get('files', []))
        if hit:
            changed += hit
            if not args.dry_run:
                json.dump(man, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('%s：%d/%d 条有标注' % (os.path.basename(path), hit, len(man.get('files', []))))
    print('共 %d 条清单项，%d 条合入了 GLM 说明%s' % (
        total, changed, '（dry-run，未写盘）' if args.dry_run else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
