#!/usr/bin/env python3
"""把投票结果整理成一份可直接拿去用的字体清单。

输入：out/stats-r<轮>.json（喜欢/不喜欢）+ vendor-fonts/manifest.json（许可、文件、体积）
输出：docs/字体终选清单.md

为什么要有这一步：投票日志是给机器看的，真要用的时候你需要的是
"我该拿哪个文件、许可能不能用、嵌网页多大、@font-face 怎么写"。

用法：
    python3 tools/font-report.py
"""
import json
import os
import sys
from collections import defaultdict
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, 'vendor-fonts', 'manifest.json')
OUT = os.path.join(ROOT, 'docs', '字体终选清单.md')

CAT_NAME = {'SANS_SERIF': '无衬线（正文/UI）', 'SERIF': '衬线（长文/书卷）',
            'MONOSPACE': '等宽（代码）', 'HANDWRITING': '手写/书法（点缀）',
            'DISPLAY': '展示体（标题）', 'UNKNOWN': '未分类'}
OK_CLASS = ('permissive',)


def load_stats(rounds):
    out = {}
    for r in rounds:
        p = os.path.join(ROOT, 'out', 'stats-r%s.json' % r)
        if os.path.isfile(p):
            out[r] = json.load(open(p, encoding='utf-8'))
    return out


def main():
    fonts = json.load(open(FONTS, encoding='utf-8'))['items']
    stats = load_stats(['f1', 'c1', 'f2', 'c2'])
    if not stats:
        sys.exit('还没有任何投票统计 —— 先跑 tools/analyze-votes.py')

    like = set()
    dislike = set()

    def norm(fid):
        """配色交叉轮的 id 是 `<字体>-<配色>`，统一还原成字体 id 再统计，否则同一个字体
        会以 `lato` / `lato-night` / `lato-ocean` 三种身份各占一行。"""
        head = fid.rsplit('-', 1)[0]
        return head if head in fonts else fid

    # 中文的结论只取 c1（中文压力样本那一轮）；拉丁只取 f1/f2。
    # f1 里也混了 12 个中文字体，但那一轮的样本是拉丁为主 —— 同一字体在 f1 和 c1 结果不同的
    # 有好几个（霞鹜文楷 TC、马善政在 f1 被喜欢、在 c1 被否），把两边并起来就是自相矛盾。
    def grab(rounds, key):
        out = set()
        for r in rounds:
            if r in stats:
                out |= {norm(f) for f in stats[r][key]}
        return out

    cjk_like = grab(['c1'], 'like')
    cjk_no = grab(['c1'], 'dislike')
    latin_like = grab(['f1', 'f2'], 'like')
    latin_no = grab(['f1'], 'dislike')

    cjk = [f for f in fonts if fonts[f].get('script') == 'cjk']
    latin = [f for f in fonts if fonts[f].get('script') != 'cjk']

    def row(fid):
        rec = fonts[fid]
        files = rec.get('files') or []
        return '| `%s` | %s | %s | %.1f MB | %s |' % (
            fid, rec.get('name') or fid, rec.get('license', '?'),
            rec.get('size', 0) / 1048576.0, ' '.join(files)[:46])

    L = []
    L.append('# 字体终选清单')
    L.append('')
    L.append('> 由 `tools/font-report.py` 从投票统计 + `vendor-fonts/manifest.json` 生成，别手改。')
    L.append('> 结论全部来自左右键二选一，日志在 `out/votes-r*.jsonl`。')
    L.append('')

    rounds_tbl = [('r1', '第 1 轮 · 组件库'), ('u1', 'u1 · 社区组件'),
                  ('f1', 'f1 · 拉丁字体'), ('c1', 'c1 · 中文字体'),
                  ('c2', 'c2 · 中文×配色'), ('f2', 'f2 · 拉丁×配色')]
    L.append('| 轮次 | 已投 | 喜欢 | 不喜欢 | 净好感 |')
    L.append('| --- | --- | --- | --- | --- |')
    for key, label in rounds_tbl:
        r = 'r%s' % key if key.startswith('u') else key
        s = stats.get(r)
        if not s:
            continue
        n = len(s['like']) + len(s['dislike'])
        L.append('| %s | %d/%d | %d | %d | %+.0f%% |' % (
            label, s['voted'], s['total'], len(s['like']), len(s['dislike']), s['net'] if n else 0))
    L.append('')

    # ---- 中文字体
    cjk_like = sorted([f for f in cjk if f in cjk_like])
    cjk_no = sorted([f for f in cjk if f in cjk_no])
    L.append('## 中文字体：留下的 %d 个' % len(cjk_like))
    L.append('')
    L.append('c2 那轮 6 个字体 × 5 套配色共 30 票，**29 票喜欢** —— 说明这五套底色/前景'
             '（纯白 / 米黄纸 / 近黑 / 深蓝 / 浅绿）配中文字体都成立，**配色不是筛选点，字形才是**。')
    L.append('')
    L.append('⚠ 同一个字体在 f1（拉丁样本）和 c1（中文压力样本）里结果不同：霞鹫文楷 TC、'
             '马善政、龙藏、芫荽楷 在 f1 被喜欢，在 c1 被否。中文字体只看 c1 的结论 —— '
             '“字体好不好”离不开“用什么文字去试”，样本本身也是个变量。')
    L.append('')
    L.append('| 字体 | 名称 | 许可 | 全量体积 | 文件 |')
    L.append('| --- | --- | --- | --- | --- |')
    for f in cjk_like:
        L.append(row(f))
    L.append('')
    if cjk_no:
        L.append('**被否的中文（别用）**：' + '、'.join(
            '`%s`' % f for f in cjk_no))
        L.append('')

    # ---- 拉丁字体按类
    latin_like_list = sorted([f for f in latin if f in latin_like])
    L.append('## 拉丁字体：留下的 %d 个（按用途分组）' % len(latin_like_list))
    L.append('')
    groups = defaultdict(list)
    for f in latin_like_list:
        groups[fonts[f].get('category') or 'UNKNOWN'].append(f)
    order = ['SANS_SERIF', 'SERIF', 'MONOSPACE', 'DISPLAY', 'HANDWRITING', 'UNKNOWN']
    for cat in order:
        arr = sorted(groups.get(cat, []))
        if not arr:
            continue
        L.append('### %s · %d 个' % (CAT_NAME.get(cat, cat), len(arr)))
        L.append('')
        L.append('| 字体 | 名称 | 许可 | 体积 | 文件 |')
        L.append('| --- | --- | --- | --- | --- |')
        for f in arr:
            L.append(row(f))
        L.append('')

    # ---- 直接能抄的 CSS
    L.append('## 直接能用的一段 CSS')
    L.append('')
    L.append('把 `<字体id>` 换成上表里的 id，`<文件>` 换成该行"文件"列的内容：')
    L.append('')
    L.append('```css')
    L.append('@font-face {')
    L.append('  font-family: "zj-cjk";')
    L.append('  src: url("/fonts/<文件>") format("truetype");')
    L.append('  font-weight: 100 900;          /* 可变字体才要写范围，静态字体删掉这行 */')
    L.append('  font-display: swap;')
    L.append('}')
    L.append('')
    L.append('body { font-family: "zj-cjk", "Noto Sans SC", system-ui, sans-serif; }')
    L.append('```')
    L.append('')

    # ---- 子集化
    L.append('## 用之前必须先子集化（中文字体全量 5~50MB）')
    L.append('')
    L.append('```bash')
    L.append('# 只要常用 3500 字 + 拉丁，一般能从 17MB 压到 1~2MB')
    L.append('pyftsubset <文件> --text-file=常用字3500.txt \\')
    L.append('  --flavor=woff2 --layout-features="*" --output-file=font.woff2')
    L.append('')
    L.append('# 或者按实际用到的字自动切（项目里跑一遍，产出最小）')
    L.append('npx cn-font-split -i <文件> -o dist/       # 会切成多个分片，按需加载')
    L.append('```')
    L.append('')
    L.append('**许可义务**：OFL 要求随分发附带许可原文（`vendor-fonts/<id>/OFL.txt`），')
    L.append('带保留字体名（RFN）的（霞鹜系列）**改过字形就不能再叫原名**。')
    L.append('')

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('→ %s' % os.path.relpath(OUT, ROOT))
    print('  中文留下 %d 个（否掉 %d 个），拉丁留下 %d 个' % (
        len(cjk_like), len(cjk_no), len(latin_like_list)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
