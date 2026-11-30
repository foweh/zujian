#!/usr/bin/env python3
"""把开源组件集仓库里的 HTML 示例，抽成一个个独立可渲染的组件片段。

为什么不做"爬网站"：网页代码默认"保留所有权利"，没有 LICENSE 就没有再分发权。
而 HyperUI / Flowbite / DaisyUI 这些仓库是 MIT，每个示例文件本来就摆在那里等你去用。
同样的活儿，从仓库拿 = 有授权可追溯（repo + commit + LICENSE），从站点扒 = 只有一张截图级的产物。

产物：
    vendor/components/<source>/<族>/<类目>/<n>.html   自包含片段（只差一份 tailwind.css）
    vendor/components/manifest.json                  每个片段的来源、commit、许可

用法：
    python3 tools/extract-snippets.py                 # 抽 HyperUI 全部
    python3 tools/extract-snippets.py --only hyperui --limit-per-cat 8
"""
import argparse
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(ROOT, 'vendor')
OUT = os.path.join(ROOT, 'vendor', 'components')
MANIFEST = os.path.join(OUT, 'manifest.json')

CAT_NAME = {
    'accordions': '折叠面板', 'alerts': '提示条', 'announcements': '公告条',
    'app-shells': '应用外壳', 'avatars': '头像', 'badges': '徽章',
    'banners': '横幅', 'blog-cards': '博客卡片', 'breadcrumbs': '面包屑',
    'buttons': '按钮', 'cards': '卡片', 'carousels': '轮播', 'charts': '图表',
    'checkboxes': '复选框', 'comments': '评论', 'cta': '行动号召',
    'date-pickers': '日期选择', 'dropdowns': '下拉菜单', 'empty-states': '空状态',
    'faqs': '常见问题', 'features': '特性区块', 'file-uploaders': '文件上传',
    'filter-bars': '筛选栏', 'footers': '页脚', 'form-layouts': '表单布局',
    'galleries': '图片墙', 'headings': '标题区块', 'headers': '页头',
    'heroes': '首屏', 'inputs': '输入框', 'kbd': '按键提示', 'lists': '列表',
    'loaders': '加载态', 'menus': '菜单', 'modals': '模态框', 'navbars': '导航栏',
    'newsletters': '订阅块', 'notifications': '通知', 'pagination': '分页',
    'pricing': '价格表', 'progress': '进度条', 'quotes': '引言', 'radios': '单选框',
    'ratings': '评分', 'selects': '选择框', 'sidebars': '侧边栏', 'skeletons': '骨架屏',
    'sliders': '滑块', 'stats': '数据块', 'steps': '步骤条', 'tables': '表格',
    'tabs': '标签页', 'team': '团队介绍', 'testimonials': '评价', 'textareas': '文本域',
    'timelines': '时间线', 'toggles': '开关', 'tooltips': '气泡提示',
    'templates': '整页模板',
}


def body_inner(html):
    m = re.search(r'<body[^>]*>(.*?)</body>', html, re.S | re.I)
    return (m.group(1) if m else html).strip()


def clean(body):
    """去掉脚本和站点级噪音。

    示例页里的 <script> 是组件集自己的交互脚本（开合、轮播），保留会带来额外依赖；
    投票只看长相，所以先剥掉。真要拿回去用，去原仓库那个 commit 里取完整文件。
    """
    body = re.sub(r'<script[^>]*>.*?</script>', '', body, flags=re.S | re.I)
    body = re.sub(r'<link[^>]*>', '', body, flags=re.I)
    body = re.sub(r'\sdata-(?!state)[a-z-]+="[^"]*"', '', body)   # 留 data-* 状态钩子
    body = re.sub(r'\shref="(?!#)[^"]*"', ' href="#"', body)
    # 图片：示例里的 src 指向站点自己的 /images/...，本地不存在就是裂图。
    # 去掉 src、保住原尺寸，换一块中性底色 —— 版式和留白还在，也不假装有图。
    def img(m):
        tag = re.sub(r'\ssrcset="[^"]*"', '', m.group(0))
        tag = re.sub(r'\ssrc="[^"]*"', '', tag)
        if 'style="' in tag:
            return tag.replace('style="', 'style="background:#e9ecf1;', 1)
        # 注意结尾可能是 `>` 也可能是 `/>`（示例里有大量自闭合写法），插在斜杠前才是合法标签
        if tag.rstrip().endswith('/>'):
            return tag.rstrip()[:-2].rstrip() + ' style="background:#e9ecf1" />'
        return tag.rstrip()[:-1].rstrip() + ' style="background:#e9ecf1">'
    body = re.sub(r'<img[^>]*>', img, body, flags=re.I)
    return body.strip()


def wrap(body, css_href, title):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<link rel="stylesheet" href="%s">'
            '<style>html,body{margin:0;min-height:100%%;background:#fff}'
            'body{font-family:system-ui,"PingFang SC",sans-serif}'
            '.zj-stage{padding:16px;box-sizing:border-box}</style></head>'
            '<body><div class="zj-stage">%s</div></body></html>\n' % (css_href, body))


def extract_hyperui(limit_per_cat):
    """HyperUI：public/examples/<族>/<类目>/<n>.html —— 目录本身就是分类，不用猜。"""
    base = os.path.join(VENDOR, 'hyperui', 'public', 'examples')
    if not os.path.isdir(base):
        return []
    man = json.load(open(os.path.join(VENDOR, 'manifest.json'), encoding='utf-8'))['items']
    commit = (man.get('hyperui') or {}).get('commit', '')
    items = []
    for family in sorted(os.listdir(base)):
        fdir = os.path.join(base, family)
        if not os.path.isdir(fdir):
            continue
        for cat in sorted(os.listdir(fdir)):
            cdir = os.path.join(fdir, cat)
            if not os.path.isdir(cdir):
                continue
            files = sorted(f for f in os.listdir(cdir) if f.endswith('.html'))
            if limit_per_cat:
                files = files[:limit_per_cat]
            for fn in files:
                src = open(os.path.join(cdir, fn), encoding='utf-8', errors='replace').read()
                body = clean(body_inner(src))
                if len(body) < 60:
                    continue
                sid = '%s-%s-%s' % (family, cat, os.path.splitext(fn)[0])
                dest_dir = os.path.join(OUT, 'hyperui', family, cat)
                os.makedirs(dest_dir, exist_ok=True)
                # css 相对路径：vendor/components/hyperui/<族>/<类目>/ → ../../../tailwind.css
                open(os.path.join(dest_dir, fn), 'w', encoding='utf-8').write(
                    wrap(body, '../../../tailwind.css', sid))
                items.append({
                    'id': sid, 'source': 'hyperui', 'family': family, 'category': cat,
                    'categoryName': CAT_NAME.get(cat, cat),
                    'file': 'hyperui/%s/%s/%s' % (family, cat, fn),
                    'repo': 'markmead/hyperui', 'commit': commit,
                    'license': 'MIT', 'licenseClass': 'permissive',
                    'note': '%s · %s' % (family, CAT_NAME.get(cat, cat)),
                    'chars': len(body),
                })
    return items


SOURCES = {'hyperui': extract_hyperui}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='hyperui')
    ap.add_argument('--limit-per-cat', type=int, default=0)
    args = ap.parse_args()

    items = []
    for name in [s.strip() for s in args.only.split(',') if s.strip()]:
        fn = SOURCES.get(name)
        if not fn:
            print('未知源 %s（可选：%s）' % (name, ','.join(SOURCES)))
            continue
        got = fn(args.limit_per_cat)
        print('  %-10s %d 个片段' % (name, len(got)))
        items += got
    if not items:
        sys.exit('没抽到任何片段')

    os.makedirs(OUT, exist_ok=True)
    old = {}
    if os.path.exists(MANIFEST):
        try:
            old = {i['id']: i for i in json.load(open(MANIFEST, encoding='utf-8'))['items']}
        except ValueError:
            old = {}
    old.update({i['id']: i for i in items})
    json.dump({'items': sorted(old.values(), key=lambda i: i['id'])},
              open(MANIFEST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    fam = {}
    for i in items:
        fam[i['family']] = fam.get(i['family'], 0) + 1
    print('共 %d 个片段 → vendor/components/ ；按族：%s' % (len(items), fam))
    return 0


if __name__ == '__main__':
    sys.exit(main())
