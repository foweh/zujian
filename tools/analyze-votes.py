#!/usr/bin/env python3
"""读投票日志，出统计。

原则：日志是唯一真相。先把 jsonl 从头回放一遍（undo 会把之前那一票抵消），
得到每个组件的最终态度，再和 demos/manifest-r<轮>.json 里的类别、许可对上。

输出：
    docs/统计-r<轮>.md   给人看的
    out/stats-r<轮>.json 给下次生成用的（哪些被否了、哪些直接可以拿）

用法：
    python3 tools/analyze-votes.py --round 1
    python3 tools/analyze-votes.py --round 1 --md      # 同时打印到屏幕
"""
import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_log(round_no):
    path = os.path.join(ROOT, 'out', 'votes-r%s.jsonl' % round_no)
    if not os.path.exists(path):
        return None, []
    recs = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                recs.append(json.loads(line))
            except ValueError:
                continue
    return path, recs


def replay(recs):
    """回放成最终状态：id -> (vote, ms)"""
    final = {}
    for r in recs:
        iid = r.get('id')
        if not iid:
            continue
        if r.get('vote') == 'undo':
            final.pop(iid, None)
        else:
            final[iid] = (r['vote'], r.get('ms'))
    return final


def pct(x):
    return ('%+.0f%%' % x) if x == x else '—'


def net(likes, dislikes):
    """净好感：喜欢占 (喜欢+不喜欢) 的百分比再折成 -100..+100"""
    n = likes + dislikes
    if n == 0:
        return float('nan')
    return (likes - dislikes) * 100.0 / n


def bar(v, width=12):
    if v != v:
        return ''
    n = int(round(abs(v) / 100.0 * width))
    return ('█' * n) if v > 0 else ('░' * n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--round', default='1')
    ap.add_argument('--md', action='store_true')
    ap.add_argument('--fast-ms', type=int, default=350,
                    help='停留低于这个毫秒数记为疑似手滑')
    args = ap.parse_args()

    path, recs = load_log(args.round)
    if path is None:
        print('没有 out/votes-r%s.jsonl —— 还没投过？' % args.round)
        return 1
    man_path = os.path.join(ROOT, 'demos', 'manifest-r%s.json' % args.round)
    if not os.path.exists(man_path):
        print('缺 %s —— 先跑 tools/gen-demos.py --round %s' % (man_path, args.round))
        return 1

    items = {it['id']: it for it in json.load(open(man_path, encoding='utf-8'))['files']}
    final = replay(recs)

    voted = [i for i in items if i in final]
    unvoted = [i for i in items if i not in final]
    likes = [i for i in voted if final[i][0] == 'like']
    dislikes = [i for i in voted if final[i][0] == 'dislike']
    skips = [i for i in voted if final[i][0] == 'skip']

    fast = sorted([(final[i][1] or 0, i) for i in voted if (final[i][1] or 0) < args.fast_ms])

    # 分类
    by_cat = defaultdict(lambda: {'like': 0, 'dislike': 0, 'skip': 0, 'total': 0})
    for iid, it in items.items():
        c = by_cat[it['category']]
        c['total'] += 1
        if iid in final:
            c[final[iid][0]] += 1

    # 许可
    by_lic = defaultdict(lambda: {'like': 0, 'dislike': 0, 'skip': 0, 'total': 0})
    for iid, it in items.items():
        c = by_lic[it.get('license') or '?']
        c['total'] += 1
        if iid in final:
            c[final[iid][0]] += 1

    cat_name = {}
    for it in items.values():
        cat_name[it['category']] = it['categoryName']

    L = []
    L.append('# 组件投票统计 · 第 %s 轮' % args.round)
    L.append('')
    L.append('> 生成于 %s，数据源 `out/votes-r%s.jsonl`（%d 条原始记录，含撤销）。' %
             (time.strftime('%Y-%m-%d %H:%M'), args.round, len(recs)))
    L.append('')
    L.append('| 指标 | 值 |')
    L.append('| --- | --- |')
    L.append('| 候选总数 | %d |' % len(items))
    L.append('| 已投 | %d |' % len(voted))
    L.append('| 喜欢 | %d |' % len(likes))
    L.append('| 不喜欢 | %d |' % len(dislikes))
    L.append('| 跳过 | %d |' % len(skips))
    L.append('| 未投 | %d |' % len(unvoted))
    L.append('| 净好感 | %s |' % pct(net(len(likes), len(dislikes))))
    L.append('')

    if fast:
        L.append('## 疑似手滑（停留 <%d ms，建议复核）' % args.fast_ms)
        L.append('')
        L.append('| 组件 | 态度 | 停留 |')
        L.append('| --- | --- | --- |')
        for ms, iid in fast[:20]:
            L.append('| `%s` | %s | %d ms |' % (iid, final[iid][0], ms))
        L.append('')

    L.append('## 按类别')
    L.append('')
    L.append('| 类别 | 已投/总数 | 喜欢 | 不喜欢 | 跳过 | 净好感 | |')
    L.append('| --- | --- | --- | --- | --- | --- | --- |')
    for c, v in sorted(by_cat.items(), key=lambda kv: (net(kv[1]['like'], kv[1]['dislike'])
                                                      if kv[1]['like'] + kv[1]['dislike'] else -999),
                       reverse=True):
        v = dict(v)
        n = net(v['like'], v['dislike'])
        L.append('| %s | %d/%d | %d | %d | %d | %s | %s |' %
                 (cat_name.get(c, c), v['like'] + v['dislike'] + v['skip'], v['total'],
                  v['like'], v['dislike'], v['skip'], pct(n), bar(n)))
    L.append('')

    L.append('## 按许可')
    L.append('')
    L.append('| 许可 | 已投/总数 | 喜欢 | 不喜欢 | 净好感 |')
    L.append('| --- | --- | --- | --- | --- |')
    for lic, v in sorted(by_lic.items(), key=lambda kv: -kv[1]['total']):
        v = dict(v)
        L.append('| %s | %d/%d | %d | %d | %s |' %
                 (lic, v['like'] + v['dislike'] + v['skip'], v['total'],
                  v['like'], v['dislike'], pct(net(v['like'], v['dislike']))))
    L.append('')

    def table(title, ids):
        L.append('## ' + title)
        L.append('')
        if not ids:
            L.append('（无）')
            L.append('')
            return
        L.append('| 组件 | 类别 | 许可 | 说明 | 仓库 |')
        L.append('| --- | --- | --- | --- | --- |')
        for iid in ids:
            it = items[iid]
            L.append('| `%s` | %s | %s | %s | %s |' %
                     (iid, it['categoryName'], it['license'], it['note'], it['repo']))
        L.append('')

    table('喜欢的（可以直接拿走的候选）', sorted(likes))
    table('不喜欢的', sorted(dislikes))
    if skips:
        table('跳过的（没看清/拿不准，下轮再看）', sorted(skips))
    if unvoted:
        table('还没投的', sorted(unvoted))

    md = '\n'.join(L)
    out_md = os.path.join(ROOT, 'docs', '统计-r%s.md' % args.round)
    os.makedirs(os.path.dirname(out_md), exist_ok=True)
    open(out_md, 'w', encoding='utf-8').write(md + '\n')

    stats = {
        'round': args.round,
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'total': len(items), 'voted': len(voted),
        'like': sorted(likes), 'dislike': sorted(dislikes), 'skip': sorted(skips),
        'unvoted': sorted(unvoted),
        'net': net(len(likes), len(dislikes)),
        'fast_votes': [{'id': i, 'ms': ms, 'vote': final[i][0]} for ms, i in fast],
        'by_category': {c: dict(v) for c, v in by_cat.items()},
        'by_license': {c: dict(v) for c, v in by_lic.items()},
        'items': {iid: {'vote': final[iid][0], 'ms': final[iid][1],
                        'category': items[iid]['category'],
                        'license': items[iid]['license'],
                        'repo': items[iid]['repo']}
                  for iid in voted},
    }
    out_json = os.path.join(ROOT, 'out', 'stats-r%s.json' % args.round)
    json.dump(stats, open(out_json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print('已投 %d/%d，净好感 %s' % (len(voted), len(items), pct(stats['net'])))
    print('→ %s' % os.path.relpath(out_md, ROOT))
    print('→ %s' % os.path.relpath(out_json, ROOT))
    if args.md:
        print()
        print(md)
    return 0


if __name__ == '__main__':
    sys.exit(main())
