#!/usr/bin/env python3
"""按 catalog + vendor/manifest 生成投票用的 demo 页面，并写出 demos/manifest-r<轮>.json。

三种预览形态（manifest 里 preview 字段决定）：

- uniform  ：库里所有的都渲染**同一份内容**（标题/段落/表单/按钮/卡片/表格），
             只有 class 写法不同 —— 这是控制变量：投出来的喜好只能归因于库本身。
- effects  ：从 CSS 里正则抽出效果类名，摆成网格，一格一个效果（hover/加载动画这类库，
             手写几十个变体没有意义，直接照着库里的类名生成才是忠实的）。
- custom   ：demos-src/custom/<id>.html 手工写（需要 JS 初始化的库）。

用法：
    python3 tools/gen-demos.py --round 1
    python3 tools/gen-demos.py --round 1 --force
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(ROOT, 'vendor')
DEMOS = os.path.join(ROOT, 'demos')
CUSTOM = os.path.join(ROOT, 'demos-src', 'custom')

sys.path.insert(0, os.path.join(ROOT, 'tools'))
import snippets  # noqa: E402

DEMO_CSS = """
    /* 只做版面，不碰字体/颜色/圆角 —— 那都是被比较对象自己的事 */
    html, body { margin: 0; }
    .zj-wrap { max-width: 780px; margin: 0 auto; padding: 24px 26px 40px; }
    .zj-row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin: 14px 0; }
    .zj-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; }
    .zj-grid3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
    .zj-label { margin: 10px 0 4px; }
    .zj-table { width: 100%; }
    .zj-cell { border: 1px dotted rgba(128,128,128,.45); border-radius: 10px;
               padding: 16px; display: flex; flex-direction: column; gap: 10px;
               align-items: center; justify-content: center; min-height: 96px; }
    .zj-cell-name { font: 11px/1.3 ui-monospace, monospace; opacity: .55;
                    word-break: break-all; text-align: center; }
    .zj-tag { font: 11px/1 ui-monospace, monospace; opacity: .5; }
"""

PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{title}</title>
{links}
<style>{demo_css}</style>
</head>
<body>
<main class="zj-wrap">
{body}
</main>
{scripts}
</body>
</html>
"""


def all_files(item_dir):
    out = []
    for dirpath, dirnames, filenames in os.walk(item_dir):
        dirnames[:] = [d for d in dirnames if d not in ('.git', 'node_modules')]
        for fn in filenames:
            out.append(os.path.relpath(os.path.join(dirpath, fn), item_dir))
    return out


BAD_PATH = re.compile(r'(^|/)(docs?|site|website|lang|prism|examples?|demo|'
                      r'\.storybook|test|tests|node_modules|__tests__)/', re.I)
def css_score(rel, iid):
    """候选文件的"像不像主样式"打分，越小越像。

    起因：water.css 的 dist/light.css 旁边还躺着 docs/style.css，
    primer 只有 docs/.storybook/preview.css —— 按字母序取第一个，
    投出来的就是"样式没生效的白页"，等于用坏数据污染投票。
    """
    low = rel.lower()
    score = 0
    if BAD_PATH.search(low):
        score += 100
    depth = low.count('/')
    score += depth * 3
    base = os.path.basename(low)
    stem = base.split('.')[0].replace('-', '')
    if iid.replace('-', '') in stem:
        score -= 12
    if stem in ('style', 'main', 'index', 'styles'):
        score -= 8
    if '.min.' in low:
        score += 2
    return (score, depth, low)


def resolve(item_dir, patterns, files):
    """按候选顺序找文件；支持 fnmatch 通配。

    先按 pattern 的先后（越靠前越优先），同一 pattern 内按 css_score 挑最像主样式的。
    返回相对路径或 None。
    """
    iid = os.path.basename(item_dir)
    patterns = [p % {'id': iid} for p in patterns]
    fileset = list(files)
    for pat in patterns:
        if '*' in pat or '?' in pat:
            hits = [h for h in fnmatch.filter(fileset, pat)
                    if not BAD_PATH.search(h.lower())]
            if hits:
                return sorted(hits, key=lambda h: css_score(h, iid))[0]
        elif pat in fileset:
            return pat
    return None


SASS = os.path.expanduser('~/.cache/zj-sass/node_modules/.bin/sass')
SCSS_ENTRIES = ['sass/%(id)s.scss', 'scss/%(id)s.scss', '%(id)s.scss', 'scss/main.scss',
                'sass/main.scss', 'src/index.scss', '%(id)s.sass', 'scss/style.scss',
                'gui/index.scss', 'themes/*/index.scss']


def compile_scss(item, files, vend, entry_override=None):
    """有些库（bulma 1.x、tacit）仓库里只有 scss 源，没有编译好的 css。

    这时用本机 sass 编一份 zj-build.css 放进 vendor —— 不用 CDN，离线也能投，
    而且投的就是这个 commit 的真实代码。sass 没装就返回 None，由调用方报错。
    """
    out = 'zj-build.css'
    if not os.path.exists(SASS):
        return None
    override = (snippets.SPECS.get(item['id']) or {}).get('scss')
    entry = override or resolve(vend, SCSS_ENTRIES, files)
    if not entry or entry not in files:
        return None
    # 输出放在入口文件旁边：css 里的 url("./icon/x.svg") 是相对自己所在目录的，
    # 挪到根目录会让图标全部 404。
    out = os.path.join(os.path.dirname(entry), 'zj-build.css') if os.path.dirname(entry) \
        else 'zj-build.css'
    try:
        r = subprocess.run([SASS, '--no-source-map', '--quiet', '--load-path', vend,
                            os.path.join(vend, entry), os.path.join(vend, out)],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
        if r.returncode != 0:
            sys.stderr.write('[sass] %s 编译失败：%s\n'
                             % (item['id'], r.stderr.decode('utf-8', 'replace')[:200]))
            return None
    except subprocess.TimeoutExpired:
        return None
    return out


def sample_classes(css_text, regex, cap):
    seen, out = set(), []
    for m in re.finditer(regex, css_text):
        name = m.group(1)
        if name in seen:
            continue
        seen.add(name)
        out.append(name)
    if len(out) > cap:
        step = len(out) / float(cap)
        out = [out[int(i * step)] for i in range(cap)]
    return out


def build_uniform(item, spec, files, vend):
    body = spec.get('html') or snippets.DEFAULT_HTML
    css = resolve(vend, spec.get('css') or ['%(id)s.css', 'dist/%(id)s.css',
                                            'css/%(id)s.css', '*.min.css', '*.css'], files)
    if css is None:
        css = compile_scss(item, files, vend)
    if css is None:
        raise RuntimeError('找不到主样式文件（也没有可编译的 scss）')
    extra = spec.get('extra_css') or []
    links = [css] + [resolve(vend, [p], files) for p in extra]
    links = [l for l in links if l]
    head = '\n'.join('<link rel="stylesheet" href="../vendor/%s/%s">' % (item['id'], l)
                     for l in links)
    return PAGE.format(title=item['id'], links=head, body=body,
                       demo_css=DEMO_CSS, scripts='')


def build_effects(item, spec, files, vend):
    css = resolve(vend, spec.get('css') or ['*.min.css', '*.css'], files)
    if css is None:
        raise RuntimeError('找不到样式文件')
    text = open(os.path.join(vend, css), encoding='utf-8', errors='replace').read()
    names = sample_classes(text, spec['selector_re'], spec.get('cap', 18))
    if not names:
        raise RuntimeError('从 CSS 里没抽到类名')
    tag = spec.get('tag', 'button')
    inner = spec.get('inner', '按钮')
    extra_cls = spec.get('base_class', '')
    cells = []
    for n in names:
        cls = (extra_cls + ' ' + n).strip()
        cells.append(
            '<div class="zj-cell">'
            '<%s class="%s">%s</%s>'
            '<span class="zj-cell-name">.%s</span>'
            '</div>' % (tag, cls, inner, tag, n))
    body = ('<h3 class="zj-tag">%s · %d 个效果</h3>\n<div class="zj-grid3">%s</div>'
            % (item['id'], len(names), ''.join(cells)))
    return PAGE.format(title=item['id'],
                       links='<link rel="stylesheet" href="../vendor/%s/%s">'
                             % (item['id'], css),
                       body=body, demo_css=DEMO_CSS, scripts='')


PART_PAGE = """<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="../../vendor/{iid}/{css}">
<style>html,body{{margin:0;height:100%}}
body{{display:flex;align-items:center;justify-content:center;background:#fff}}</style>
</head><body>{html}</body></html>"""

GRID_PAGE = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>{title}</title><style>{demo_css}
.zj-grid4 {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; }}
.zj-cell {{ min-height:120px; padding:0; }}
.zj-cell iframe {{ width:100%; height:110px; border:0; background:#fff; }}
</style></head><body><main class="zj-wrap">
<h3 class="zj-tag">{title} · {n} 个变体（每个一格，互不串味）</h3>
<div class="zj-grid4">{cells}</div>
</main></body></html>"""


def build_grid(item, spec, files, vend):
    """一个变体一个 iframe。

    为什么不用一个大页面：这些库全靠「同名 class 重复定义」（每份 css 都写 `.loader`），
    塞进同一页会互相覆盖，投出来的是最后一行的效果。分开装才不会骗人。
    """
    iid = item['id']
    parts = []          # (label, css 或 None, html 或 None, src 或 None)
    if spec.get('part_css'):
        for pat in spec['part_css']:
            for rel in sorted(fnmatch.filter(files, pat))[:spec.get('max_parts', 12)]:
                parts.append((os.path.basename(rel), rel, spec.get('part_html', ''), None))
    elif spec.get('pages'):
        for pat in spec['pages']:
            for rel in sorted(fnmatch.filter(files, pat))[:spec.get('max_parts', 12)]:
                label = rel.split('/')[-2] if '/' in rel else rel
                parts.append((label, None, None, rel))
    elif spec.get('classes_re'):
        css = resolve(vend, spec.get('css') or ['*.min.css', '*.css'], files)
        if css is None:
            raise RuntimeError('找不到样式文件')
        text = open(os.path.join(vend, css), encoding='utf-8', errors='replace').read()
        names = sample_classes(text, spec['classes_re'], spec.get('max_parts', 12))
        if not names:
            raise RuntimeError('没抽到类名')
        tpl = spec.get('part_html', '<div class="%s"></div>')
        for n in names:
            parts.append(('.' + n, css, tpl % n, None))
    if not parts:
        raise RuntimeError('没生成出任何变体')

    os.makedirs(os.path.join(DEMOS, '_parts'), exist_ok=True)
    cells = []
    for i, (label, css, html, src) in enumerate(parts):
        if src:
            url = '/vendor/%s/%s' % (iid, src)
        else:
            pname = '%s-%02d.html' % (iid, i)
            open(os.path.join(DEMOS, '_parts', pname), 'w', encoding='utf-8').write(
                PART_PAGE.format(iid=iid, css=css, html=html))
            url = '/demos/_parts/' + pname
        cells.append('<div class="zj-cell"><iframe src="%s" loading="lazy"></iframe>'
                     '<span class="zj-cell-name">%s</span></div>' % (url, label))
    return GRID_PAGE.format(title=iid, demo_css=DEMO_CSS, n=len(parts),
                            cells=''.join(cells))


def build_repo_demo(item, spec, files, vend):
    """仓库自带 demo 页面直接嵌（结构复杂、手写必错的库，比如 spinkit 的 12 种 spinner）"""
    page = resolve(vend, [spec['page']], files)
    if page is None:
        raise RuntimeError('仓库里没有 %s' % spec['page'])
    return None, '/vendor/%s/%s' % (item['id'], page)


def build_custom(item, spec, files, vend):
    src = os.path.join(CUSTOM, item['id'] + '.html')
    if not os.path.isfile(src):
        raise RuntimeError('缺 demos-src/custom/%s.html' % item['id'])
    return open(src, encoding='utf-8').read()


def build_tokens(item, spec, files, vend):
    """纯变量库（open-props 这类）没有组件可看，就把它真实定义出来的 token 摆出来。

    不靠猜变量名：正则扫 CSS 里的 `--name: value;`，颜色画色块，其它按名字分组列值。
    变量名/值全部来自文件本身，页面没渲染出来就说明文件里没有。
    """
    pats = [p % {'id': item['id']} for p in (spec.get('css') or ['*.css'])]
    picked = []
    for p in pats:
        hits = sorted(fnmatch.filter(files, p)) if ('*' in p or '?' in p) \
            else ([p] if p in files else [])
        for h in hits[:8]:
            if h not in picked:
                picked.append(h)
    if not picked:
        css = compile_scss(item, files, vend)
        picked = [css] if css else []
    if not picked:
        raise RuntimeError('找不到样式文件')
    css = picked[0]
    text = '\n'.join(open(os.path.join(vend, p), encoding='utf-8', errors='replace').read()
                     for p in picked)
    defs = re.findall(r'(--[a-zA-Z0-9-]+)\s*:\s*([^;{}]+);', text)
    color_re = re.compile(r'^(#|rgb|hsl|oklch|oklab|lab\(|lch\(|color\()', re.I)
    colors, others = [], []
    seen = set()
    for name, val in defs:
        if name in seen:
            continue
        seen.add(name)
        val = val.strip()
        (colors if color_re.match(val) else others).append((name, val))
    if not colors:
        raise RuntimeError('CSS 里没扫到颜色类 token')

    def fam(n):
        return n.lstrip('-').split('-')[0]

    groups = {}
    for name, val in colors:
        groups.setdefault(fam(name), []).append((name, val))

    parts = ['<h2 style="font:600 15px ui-monospace,monospace">%s · %d 个颜色 token，%d 个其它 token</h2>'
             % (item['id'], len(colors), len(others))]
    for f, arr in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:14]:
        sw = ''.join(
            '<div class="zj-cell" style="border:none;padding:6px;min-height:auto">'
            '<div style="width:100%%;height:38px;border-radius:8px;background:var(%s)"></div>'
            '<span class="zj-cell-name">%s</span></div>' % (n, n) for n, _ in arr[:14])
        parts.append('<h3 class="zj-tag">%s（%d）</h3><div class="zj-grid3">%s</div>'
                     % (f, len(arr), sw))
    body = '\n'.join(parts)
    return PAGE.format(title=item['id'],
                       links='\n'.join('<link rel="stylesheet" href="../vendor/%s/%s">'
                                       % (item['id'], p) for p in picked),
                       body=body, demo_css=DEMO_CSS, scripts='')


class Skip(Exception):
    """这轮不投这个库，理由要进报告，不能静静跳过。"""


BUILDERS = {'uniform': build_uniform, 'effects': build_effects, 'custom': build_custom,
            'tokens': build_tokens, 'grid': build_grid, 'repo-demo': build_repo_demo}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--round', type=int, required=True)
    ap.add_argument('--category')
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args()

    cat = json.load(open(os.path.join(ROOT, 'catalog.json'), encoding='utf-8'))
    man = json.load(open(os.path.join(VENDOR, 'manifest.json'), encoding='utf-8'))['items']
    os.makedirs(DEMOS, exist_ok=True)

    cats = {k: v for k, v in cat['categories'].items() if v['round'] == args.round}
    if args.category:
        cats = {k: v for k, v in cats.items() if k == args.category}
    items = [i for i in cat['items'] if i['category'] in cats]

    out, skipped, failed = [], 0, []
    for item in items:
        iid = item['id']
        vend = os.path.join(VENDOR, iid)
        if not os.path.isdir(vend):
            failed.append((iid, '还没抓下来'))
            continue
        if os.path.exists(os.path.join(DEMOS, iid + '.html')) and not args.force:
            skipped += 1
        spec = dict(snippets.SPECS.get(iid, {}))
        spec.setdefault('preview', item.get('preview', 'uniform'))
        kind = spec.get('preview')
        builder = BUILDERS.get(kind)
        if builder is None:
            failed.append((iid, '未知预览形态 %s' % kind))
            continue
        try:
            files = all_files(vend)
            res = builder(item, spec, files, vend)
            if isinstance(res, tuple):
                url = res[1]
            else:
                open(os.path.join(DEMOS, iid + '.html'), 'w', encoding='utf-8').write(res)
                url = '/demos/' + iid + '.html'
        except Exception as e:
            failed.append((iid, str(e)[:120]))
            continue

        meta = man.get(iid, {})
        out.append({
            'id': iid,
            'file': iid + '.html',
            'url': url,
            'repo': item['repo'],
            'category': item['category'],
            'categoryName': cats[item['category']]['name'],
            'license': meta.get('license_spdx', '?'),
            'licenseClass': meta.get('license_class', 'unknown'),
            'note': item.get('note', ''),
            'commit': meta.get('commit', ''),
            'preview': kind,
        })

    mpath = os.path.join(DEMOS, 'manifest-r%d.json' % args.round)
    json.dump({'round': args.round, 'files': out}, open(mpath, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('生成 demo %d 个（跳过已有 %d），清单 %s' % (len(out), skipped, mpath))
    for iid, why in failed:
        print('  ✗ %-18s %s' % (iid, why))
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())
