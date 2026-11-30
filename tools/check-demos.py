#!/usr/bin/env python3
"""检查每个 demo 页面引用的本地资源是不是都能取到 —— 起服务后跑。

为什么要有这一步：demo 是我生成的，样式路径写错、文件被剪裁掉、iframe 指向不存在的
分页，这些都不会报错，只会渲染出一个空白的白框。空白框在投票台上看起来像"这个库很丑"，
其实是坏了 —— 那就是在污染投票数据。

用法：
    python3 dev/vote_server.py &            # 先起服务
    python3 tools/check-demos.py --round 1
"""
import argparse
import json
import os
import re
import sys
from urllib.parse import urljoin, urlparse
from urllib.request import urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF_RE = re.compile(r'(?:href|src)\s*=\s*["\']([^"\']+)["\']', re.I)


def get(base, path):
    url = urljoin(base, path)
    try:
        with urlopen(url, timeout=10) as r:
            return r.status, r.read()
    except Exception as e:
        return getattr(e, 'code', 0) or 0, str(e).encode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--round', default='1')
    ap.add_argument('--base', default='http://127.0.0.1:8789')
    ap.add_argument('--deep', action='store_true', help='连 iframe/子页面里的引用也查')
    args = ap.parse_args()

    man = os.path.join(ROOT, 'demos', 'manifest-r%s.json' % args.round)
    files = json.load(open(man, encoding='utf-8'))['files']
    base = args.base.rstrip('/') + '/'

    bad, checked = [], 0
    queue = [(it['id'], it.get('url') or '/demos/' + it['file']) for it in files]
    seen = set()
    while queue:
        owner, path = queue.pop(0)
        if path in seen:
            continue
        seen.add(path)
        code, body = get(base, path.lstrip('/'))
        checked += 1
        if code != 200:
            bad.append((owner, path, 'HTTP %s' % code))
            continue
        text = body.decode('utf-8', 'replace')
        for ref in REF_RE.findall(text):
            if ref.startswith(('http://', 'https://', 'data:', '#', 'mailto:')):
                continue
            target = urljoin(path, ref)
            c2, _ = get(base, target.lstrip('/'))
            checked += 1
            if c2 != 200:
                bad.append((owner, target, 'HTTP %s（被 %s 引用）' % (c2, path)))
            elif args.deep and ('/demos/' in target or '/vendor/' in target) \
                    and target.endswith('.html') and target not in seen:
                queue.append((owner, target))

    print('检查 %d 个地址，坏了 %d 个' % (checked, len(bad)))
    for o, t, why in bad:
        print('  ✗ %-18s %-60s %s' % (o, t, why))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
