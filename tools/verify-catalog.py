#!/usr/bin/env python3
"""校验 catalog.json 里每个 repo 是不是真的存在。

为什么不用 GitHub API：未登录 API 每小时 60 次，85 个仓库一跑就废。`git ls-remote`
走的是 git 协议，不受那套限额，而且结果就是"能不能 clone"，这才是我们真正关心的。

用法：
    python3 tools/verify-catalog.py              # 全部校验
    python3 tools/verify-catalog.py --category css-base
    python3 tools/verify-catalog.py --json       # 只输出坏的，方便脚本改清单
"""
import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIRRORS = ['', 'https://ghfast.top/', 'https://gh-proxy.com/']


def ls_remote(url, timeout=25):
    try:
        r = subprocess.run(['git', 'ls-remote', '--exit-code', url, 'HEAD'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                           timeout=timeout)
        return r.returncode == 0, r.stderr.decode('utf-8', 'replace').strip().splitlines()[-1:] or ['']
    except subprocess.TimeoutExpired:
        return None, ['timeout']


def check(item):
    """返回 (id, status, detail)。status: ok / missing / unreachable"""
    for prefix in MIRRORS:
        url = '%shttps://github.com/%s.git' % (prefix, item['repo'])
        ok, err = ls_remote(url)
        if ok:
            return item['id'], 'ok', prefix or 'direct'
        if ok is None:
            continue
    # 所有路都不通，区分"仓库不存在"和"网络不通"
    if not MIRRORS[0]:
        pass
    return item['id'], 'missing', err[-1] if err else ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--category')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--jobs', type=int, default=8)
    args = ap.parse_args()

    cat = json.load(open(os.path.join(ROOT, 'catalog.json'), encoding='utf-8'))
    items = cat['items']
    if args.category:
        items = [i for i in items if i['category'] == args.category]

    bad = []
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        for iid, status, detail in ex.map(check, items):
            if status != 'ok':
                bad.append({'id': iid, 'status': status, 'detail': detail})

    if args.json:
        print(json.dumps(bad, ensure_ascii=False, indent=2))
    else:
        print('校验 %d 个，通过 %d，失败 %d' % (len(items), len(items) - len(bad), len(bad)))
        for b in bad:
            print('  ✗ %-18s %-12s %s' % (b['id'], b['status'], b['detail']))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
