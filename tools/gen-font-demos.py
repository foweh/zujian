#!/usr/bin/env python3
"""给每个字体生成一张对照页，并写出投票清单。

控制变量的做法（照 EXP-0010）：
- **同一段文字**、同一字号、同一行高、同一留白，只有字体在变。
- 颜色与底色走 CSS 变量，可由 URL 参数覆盖；不带参数就是中性白底黑字。所以：
  - 第 1 轮（f1）：只看字体，颜色锁死 → 结论是"这个字体好不好看、好不好读"
  - 第 2 轮（f2）：取 f1 里活下来的字体 × 若干配色/底色 → 结论是"这套字配这个色行不行"
  两轮结论不串味，因为一次只动一个维度。

用法：
    python3 tools/gen-font-demos.py                                  # 第 1 轮，中性配色
    python3 tools/gen-font-demos.py --round f2 --only lato,inter --palettes 5
    python3 tools/gen-font-demos.py --force
"""
import argparse
import json
import os
import sys
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, 'vendor-fonts')
MAN = os.path.join(FONTS, 'manifest.json')
DEMOS = os.path.join(ROOT, 'demos', 'fonts')

# 中性 + 4 套备选。都是"深色文本压在底色上"的可读组合，避免因为看不清而差评。
PALETTES = [
    ('neutral', '#ffffff', '#111111', '#8a8a8a'),
    ('paper',   '#f6f1e7', '#2b2118', '#8c7a63'),
    ('night',   '#0f1115', '#f2f4f8', '#7c8595'),
    ('ocean',   '#0b2740', '#e8f2ff', '#6f9dc4'),
    ('mint',    '#eef7f1', '#14321f', '#5c8a6e'),
]

PAGE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>{family}</title>
<style>
  :root {{ --bg: #ffffff; --fg: #111111; --ac: #8a8a8a; }}
  @font-face {{
    font-family: "zjfont";
    src: url("../../vendor-fonts/{family}/{file}") format("{fmt}");
    font-weight: 100 900;
    font-display: block;
  }}
  html, body {{ margin: 0; background: var(--bg); color: var(--fg); }}
  .card {{ font-family: "zjfont", system-ui, sans-serif;
           padding: 26px 30px; max-width: 820px; margin: 0 auto; }}
  .tag {{ font: 11px/1 ui-monospace, monospace; color: var(--ac); letter-spacing: .04em; }}
  .display {{ font-size: 46px; line-height: 1.15; margin: 10px 0 4px; font-weight: 400; }}
  .hv2 {{ font-size: 22px; line-height: 1.4; margin: 6px 0 14px; }}
  .body {{ font-size: 16px; line-height: 1.75; margin: 0 0 10px; }}
  .small {{ font-size: 13px; line-height: 1.6; color: var(--ac); }}
  .num {{ font-size: 19px; margin-top: 12px; letter-spacing: .02em; }}
  .rule {{ height: 1px; background: var(--ac); opacity: .25; margin: 14px 0; }}
</style></head>
<body>
<div class="card">
  <div class="tag">{family} · {label}</div>
{content}
  <div class="small">{license} · {designer}</div>
</div>
<script>
  // 配色只从查询参数来；不带参数就是中性白底黑字（第 1 轮的样子）
  (function () {{
    var q = new URLSearchParams(location.search);
    var map = {{ bg: '--bg', fg: '--fg', ac: '--ac' }};
    Object.keys(map).forEach(function (k) {{
      var v = q.get(k);
      if (v) document.documentElement.style.setProperty(map[k], v.charAt(0) === '#' ? v : '#' + v);
    }});
  }})();
</script>
</body></html>
"""

FMT = {'.ttf': 'truetype', '.otf': 'opentype', '.woff2': 'woff2', '.woff': 'woff'}

# 通用样本：拉丁为主，中文顺带看一眼
CONTENT_MIXED = """  <div class="display">山月记 Nightfall</div>
  <div class="hv2">把复杂的事情说清楚，是设计的本分。</div>
  <div class="rule"></div>
  <p class="body">同一段文字、同一字号、同一留白，只有字体不同。请看字形、字距、重心，
  以及整段读下来的速度感。这一段故意写长一点，好让你判断连续阅读累不累。</p>
  <p class="body">The quick brown fox jumps over the lazy dog. 0123456789 ABC abc
  — ￥ $ % &amp; ？！“引号”《书名》。</p>
  <div class="num">0123456789 · 一 二 三 四 五 · 0.618</div>
"""

# 中文专项：判断中文字体要看这些 —— 笔画转折、部件疏密、标点占位、竖排标的字、
# 常用字密集段（读起来累不累），以及和拉丁/数字混排时的比例对不对。
CONTENT_CJK = """  <div class="display">山月记 · 夜航</div>
  <div class="hv2">设计不是把东西弄好看，是把话说清楚。</div>
  <div class="rule"></div>
  <p class="body">国字的骨架在于横平竖直之间的那口气。永字八法、凹凸晝夜、鬱鬱蔥蔥、
  醫蠶響籲——部件越密越能看出字面大小是否整齐。竖排标的：、、。；：！？「」『』（）——</p>
  <p class="body">常用字连排：的一是在不了有和人这中大为上个国我以要他时来用们生到作地于出就分对成会可主发年动同工也能下过子说产种面而方后多定行学法所民得经十三之进着等部度家电力里如水化高自二理起小物现实加量都两体制机当使点从业本去把性好应开它合还因由其些然前外天政四日那社义事平形相全表间样与关各重新线内数正心反你明看原又么利比或但质气第向道命此变条只没结解问意建月公无系军很情者最立代想已通并提直题党程展五果料象员革位入常文总次品式活设及管特件长求老头基资边流路级少图山统接知较将组见计别她手角期根论运农指几九区强放决西被干做必战先回则任取据处队南给色光门即保治北造百规热领七海口东导器压志世金增争济阶油思术极交受联什认六共权收证改清己美再采转更单风切打白教速花带安场身车例真务具万每目至达走积示议声报斗完类八离华名确才科张信马节话米整空元况今集温传土许步群广石记需段研界拉林律叫且究观越织装影算低持音众书布复容儿须际商非验连断深难近矿千周委素技备半办青省列习响约支般史感劳便团往酸历市克何除消构府称太准精值号率族维划选标写存候毛亲快效斯院查江型眼王按格养易置派层片始却专状育厂京识适属圆包火住调满县局照参红细引听该铁价严龙飞</p>
  <p class="body">混排：2026 年 11 月 30 日 · iPhone 15 Pro · ￥1,299.00 · 98.6% · A/B 测试 · 35mm</p>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--round', default='f1')
    ap.add_argument('--only')
    ap.add_argument('--palettes', type=int, default=1,
                    help='每个字体生成几套配色（1=只中性；>1 做 f2 颜色交叉）')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--cjk', action='store_true',
                    help='用中文字体专用样本（笔画转折、密部件、标点、常用字连排）')
    ap.add_argument('--cjk-only', action='store_true',
                    help='只处理 script=cjk 的字体')
    ap.add_argument('--latin-only', action='store_true',
                    help='只处理 script!=cjk 的字体（拉丁轮不该混进中文字体）')
    args = ap.parse_args()

    if not os.path.isfile(MAN):
        sys.exit('没有 vendor-fonts/manifest.json —— 先跑 tools/fetch-fonts.py')
    items = json.load(open(MAN, encoding='utf-8'))['items']
    ok = {k: v for k, v in items.items() if v.get('status') == 'ok'}
    if args.cjk_only:
        ok = {k: v for k, v in ok.items() if v.get('script') == 'cjk'}
    if args.latin_only:
        ok = {k: v for k, v in ok.items() if v.get('script') != 'cjk'}
    if args.only:
        want = {x.strip() for x in args.only.split(',') if x.strip()}
        ok = {k: v for k, v in ok.items() if k in want}
    if not ok:
        sys.exit('没有可用的字体（或 --only 没匹配到）')

    os.makedirs(DEMOS, exist_ok=True)
    palettes = PALETTES[:max(1, args.palettes)]
    files = []
    for family, rec in sorted(ok.items()):
        fname = rec['files'][0]
        ext = os.path.splitext(fname)[1].lower()
        label = rec.get('name') or family
        path = os.path.join(DEMOS, family + '.html')
        if not os.path.exists(path) or args.force:
            open(path, 'w', encoding='utf-8').write(PAGE.format(
                family=family, file=quote(fname), fmt=FMT.get(ext, 'truetype'),
                label=label, license=rec.get('license', '?'),
                designer=(rec.get('designer') or '')[:60],
                content=CONTENT_CJK if args.cjk else CONTENT_MIXED))

        for pname, bg, fg, accent in palettes:
            if len(palettes) == 1:
                url = '/demos/fonts/%s.html' % family
                item_id = family
                note = '%s · %s' % (label, (rec.get('designer') or '?')[:36])
            else:
                url = '/demos/fonts/%s.html?bg=%s&fg=%s&ac=%s' % (
                    family, quote(bg), quote(fg), quote(accent))
                item_id = '%s-%s' % (family, pname)
                note = '%s · 配色 %s（%s）' % (label, pname, bg)
            files.append({
                'id': item_id,
                'file': family + '.html',
                'url': url,
                'repo': 'google/fonts',
                'category': rec.get('script', 'latin'),
                'categoryName': '中文字体' if rec.get('script') == 'cjk' else '拉丁字体',
                'license': rec.get('license', '?'),
                'licenseClass': 'permissive',
                'note': note,
                'commit': '',
                'preview': 'font',
                'origin': family,
            })

    mpath = os.path.normpath(os.path.join(DEMOS, '..', 'manifest-r%s.json' % args.round))
    json.dump({'round': args.round, 'files': files},
              open(mpath, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    n_lat = sum(1 for f in files if f['category'] == 'latin')
    print('字体 demo %d 个（拉丁 %d / 中文 %d），配色 %s → %s' % (
        len(files), n_lat, len(files) - n_lat,
        ','.join(p[0] for p in palettes), os.path.relpath(mpath, ROOT)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
