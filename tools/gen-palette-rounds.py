#!/usr/bin/env python3
"""生成"配色交叉轮"：把上一轮里活下来的字体，拿几套配色/底色再投一遍。

为什么这么做（EXP-0010）：字体和配色是两个自变量。上一轮颜色锁死只测字体，
这一轮字体锁死只测配色 —— 两轮的结论才能分开用。
这一轮每个条目就是「同一个字体 × 一种配色」，配色是唯一变量。

挑字体的规则：按字体族的大类（无衬线/衬线/等宽/手写/展示）分层，
每类从"喜欢"里取前 N 个（按名字排序，保证可复现），不挑"最好看"的 —— 因为没有排名数据。

用法：
    python3 tools/gen-palette-rounds.py --from-round f1 --palettes 5 --per-cat 2
    python3 tools/gen-palette-rounds.py --from-round c1 --palettes 5 --per-cat 3
"""
import argparse
import json
import os
import subprocess
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTMAN = os.path.join(ROOT, 'vendor-fonts', 'manifest.json')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--from-round', required=True, help='上一轮（f1 或 c1）')
    ap.add_argument('--to-round', default='')
    ap.add_argument('--palettes', type=int, default=5)
    ap.add_argument('--per-cat', type=int, default=2)
    ap.add_argument('--script', default='', choices=['', 'latin', 'cjk'],
                    help='只挑某一类文字系统（f2 挑 latin，c2 挑 cjk），避免一轮里混两种')
    args = ap.parse_args()

    stats_path = os.path.join(ROOT, 'out', 'stats-r%s.json' % args.from_round)
    if not os.path.isfile(stats_path):
        sys.exit('没有 %s —— 先跑 tools/analyze-votes.py --round %s' % (stats_path, args.from_round))
    stats = json.load(open(stats_path, encoding='utf-8'))
    liked = stats.get('like') or []
    if not liked:
        sys.exit('这一轮没有"喜欢"的字体，没法做配色交叉')

    fonts = json.load(open(FONTMAN, encoding='utf-8'))['items']
    groups = defaultdict(list)
    for fid in liked:
        rec = fonts.get(fid) or {}
        if args.script and rec.get('script', 'latin') != args.script:
            continue
        key = (rec.get('script', 'latin'), rec.get('category') or 'UNKNOWN')
        groups[key].append(fid)

    picked = []
    for key in sorted(groups):
        picked += sorted(groups[key])[:args.per_cat]

    to_round = args.to_round or ('p2' if not str(args.from_round).startswith('c') else 'c2')
    cjk = all(fonts.get(f, {}).get('script') == 'cjk' for f in picked)
    cmd = [sys.executable, os.path.join(ROOT, 'tools', 'gen-font-demos.py'),
           '--round', to_round, '--only', ','.join(picked),
           '--palettes', str(args.palettes), '--force']
    if cjk:
        cmd.append('--cjk')

    print('从 %s 的喜欢里按类挑出 %d 个字体：' % (args.from_round, len(picked)))
    for key in sorted(groups):
        sel = sorted(groups[key])[:args.per_cat]
        print('  %-22s %s' % ('%s/%s' % key, ', '.join(sel) or '—'))
    print('→ 生成第 %s 轮（每个字体 × %d 套配色）' % (to_round, args.palettes))
    r = subprocess.run(cmd)
    return r.returncode


if __name__ == '__main__':
    sys.exit(main())
