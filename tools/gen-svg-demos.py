#!/usr/bin/env python3
"""给每个 SVG 图源生成一张抽样对照页，并写出投票清单。

为什么抽 24 个而不是全摆：一个图源动辄 6000 个 SVG，全塞进一页既卡又看不出风格。
等距抽样（不是取前 24 个 —— 那全是一个字母开头、同一批作者画的）才代表这个集合。

控制变量：
- 同一个画布尺寸、同一套格子、同一底色，只有图源在变
- 图标用 56px 网格，插画/纹理用 200px 网格（尺寸按类别固定，同类可比）
- 图标默认跟随 currentColor，所以配色只需要换 `?fg=` 一个参数

用法：
    python3 tools/gen-svg-demos.py                 # 图标/logo/加载 → s1；插画/纹理 → s2
    python3 tools/gen-svg-demos.py --round s1 --only lucide,tabler-icons
"""
import argparse
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SVG = os.path.join(ROOT, 'vendor-svg')
MAN = os.path.join(SVG, 'manifest.json')
DEMOS = os.path.join(ROOT, 'demos', 'svg')

KIND_NAME = {'icons': '图标集', 'logo': '品牌标识', 'spinner': '加载动画',
             'pattern': '纹理/背景', 'illustration': '插画'}
SMALL_KINDS = {'icons', 'logo', 'spinner'}
PER_PAGE = 24

PAGE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>{source}</title>
<style>
  :root {{ --bg:#ffffff; --fg:#111111; --ac:#8a8a8a; }}
  html, body {{ margin:0; background:var(--bg); color:var(--fg); }}
  .wrap {{ padding:20px 22px; }}
  .head {{ font: 11px/1.4 ui-monospace, monospace; color:var(--ac); margin-bottom:12px; }}
  .grid {{ display:grid; grid-template-columns:repeat({cols}, 1fr); gap:10px; }}
  .cell {{ display:flex; align-items:center; justify-content:center;
           height:{cell}px; border:1px dotted rgba(128,128,128,.28); border-radius:8px;
           color:var(--fg); overflow:hidden; }}
  .cell svg {{ width:{icon}px; height:{icon}px; max-width:86%; max-height:86%; fill:currentColor; }}
  .note {{ font:11px/1.5 ui-monospace, monospace; color:var(--ac); margin-top:10px;
           word-break:break-all; }}
</style></head>
<body><div class="wrap">
<div class="head">{source} · {kindname} · {count} 个中的 {n} 个（等距抽样）</div>
<div class="grid">{cells}</div>
<div class="note">{license} · {repo}</div>
</div>
<script>
  (function () {{
    var q = new URLSearchParams(location.search);
    var m = {{ bg: '--bg', fg: '--fg' }};
    Object.keys(m).forEach(function (k) {{
      var v = q.get(k);
      if (v) document.documentElement.style.setProperty(m[k], v.charAt(0) === '#' ? v : '#' + v);
    }});
  }})();
</script>
</body></html>
"""


def collect(d, cap):
    found = []
    for dirpath, dirnames, filenames in os.walk(d):
        for fn in filenames:
            if fn.lower().endswith('.svg'):
                found.append(os.path.join(dirpath, fn))
    found.sort()
    if len(found) <= cap:
        return found
    step = len(found) / float(cap)
    return [found[int(i * step)] for i in range(cap)]


def inline(path):
    try:
        text = open(path, encoding='utf-8', errors='replace').read()
    except OSError:
        return None
    text = re.sub(r'<\?xml.*?\?>', '', text, flags=re.S)
    text = re.sub(r'<!DOCTYPE.*?>', '', text, flags=re.S | re.I)
    m = re.search(r'<svg[^>]*>', text, re.S | re.I)
    if not m:
        return None
    body = text[m.start():]
    if 'viewBox' not in m.group(0) and 'width' not in m.group(0):
        return None
    # 去掉写死的宽高，交给外面的 CSS 控制（否则 2000px 的插画会撑爆格子）
    body = re.sub(r'(<svg[^>]*?)\swidth="[^"]*"', r'\1', body, count=1)
    body = re.sub(r'(<svg[^>]*?)\sheight="[^"]*"', r'\1', body, count=1)
    return body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--round')
    ap.add_argument('--only')
    ap.add_argument('--sample', type=int, default=PER_PAGE)
    args = ap.parse_args()

    if not os.path.isfile(MAN):
        sys.exit('没有 vendor-svg/manifest.json —— 先跑 tools/fetch-svg.py')
    items = json.load(open(MAN, encoding='utf-8'))['items']
    ok = {k: v for k, v in items.items() if v.get('status') == 'ok'}
    if args.only:
        want = {x.strip() for x in args.only.split(',') if x.strip()}
        ok = {k: v for k, v in ok.items() if k in want}
    if not ok:
        sys.exit('没有可用的图源（或 --only 没匹配到）')

    rounds = {
        's1': [k for k, v in ok.items() if v['kind'] in SMALL_KINDS],
        's2': [k for k, v in ok.items() if v['kind'] not in SMALL_KINDS],
    }
    if args.round:
        rounds = {args.round: list(ok.keys())}

    os.makedirs(DEMOS, exist_ok=True)
    for rnd, ids in rounds.items():
        if not ids:
            continue
        files = []
        for sid in sorted(ids):
            rec = ok[sid]
            small = rec['kind'] in SMALL_KINDS
            paths = collect(os.path.join(SVG, sid), args.sample)
            cells, used = [], 0
            for p in paths:
                svg = inline(p)
                if not svg:
                    continue
                cells.append('<div class="cell" title="%s">%s</div>'
                             % (html.escape(os.path.basename(p)), svg))
                used += 1
            if not used:
                print('  ✗ %-16s 一个 SVG 都读不出来' % sid)
                continue
            cols = 6 if small else 4
            page = PAGE.format(source=sid, kindname=KIND_NAME.get(rec['kind'], rec['kind']),
                               count=rec.get('svg_count', 0), n=used, cols=cols,
                               cell=96 if small else 230, icon=56 if small else 170,
                               cells='\n'.join(cells),
                               license=rec.get('license_spdx', '?'), repo=rec.get('repo', ''))
            open(os.path.join(DEMOS, sid + '.html'), 'w', encoding='utf-8').write(page)
            files.append({
                'id': sid,
                'file': sid + '.html',
                'url': '/demos/svg/%s.html' % sid,
                'repo': rec.get('repo', ''),
                'category': rec['kind'],
                'categoryName': KIND_NAME.get(rec['kind'], rec['kind']),
                'license': rec.get('license_spdx', '?'),
                'licenseClass': rec.get('license_class', 'unknown'),
                'note': '%s · %d 个 SVG%s' % (
                    rec.get('catalog_note', ''), rec.get('svg_count', 0),
                    '' if not rec.get('license_note') else ' · ' + rec['license_note']),
                'commit': rec.get('commit', ''),
                'preview': 'svg-grid',
            })
        mpath = os.path.join(ROOT, 'demos', 'manifest-r%s.json' % rnd)
        json.dump({'round': rnd, 'files': files}, open(mpath, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('%s: %d 个图源 → %s' % (rnd, len(files), os.path.relpath(mpath, ROOT)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
