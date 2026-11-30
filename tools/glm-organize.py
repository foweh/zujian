#!/usr/bin/env python3
"""让 GLM 给抽出来的组件片段做"编目"：中文类别、中文名、一句说明、三个标签。

为什么不让 GLM 改代码：Tailwind 的类名改动会直接改变长相，模型改一行就可能把布局弄坏，
而"投出来的差评"会记在设计头上。所以 GLM 只做**编目**（分类/命名/描述/标签），
代码保持仓库原样 —— 原样才有 commit 可追溯。

用法：
    python3 tools/glm-organize.py --limit 20      # 先试 20 个
    python3 tools/glm-organize.py                 # 全量（可后台跑）
    python3 tools/glm-organize.py --dry-run
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMP = os.path.join(ROOT, 'vendor', 'components')
MANIFEST = os.path.join(COMP, 'manifest.json')
TAGS = os.path.join(COMP, 'tags.json')
KEY_FILES = [os.path.expanduser('~/.config/mindmap/glm.env'),
             os.path.expanduser('~/.config/zhipu-glm.env')]
API = 'https://open.bigmodel.cn/api/paas/v4/chat/completions'
MODEL = 'glm-4-flash'

SYSTEM = ('你在给前端组件库编目。给一段 HTML 片段（含 Tailwind 类名）和它所在类目，'
          '只输出一行 JSON：'
          '{"kind":"中文组件类别，2-5字，如 按钮/卡片/定价表",'
          '"name":"中文短名，≤14字，必须体现这个片段和同类其它片段的差别（颜色/描边/图标/暗色/网格/带图）",'
          '"desc":"一句话说明它是什么样、适合什么场景，≤28字",'
          '"tags":["中文标签","中文标签","中文标签"]}。'
          '不要解释，不要代码块，不要多余字段。')


def load_key():
    for p in KEY_FILES:
        if os.path.isfile(p):
            for line in open(p, encoding='utf-8'):
                line = line.strip()
                if line.startswith('ZHIPU_API_KEY='):
                    return line.split('=', 1)[1].strip().strip('"\'')
    return os.environ.get('ZHIPU_API_KEY')


def skeleton(html, limit=900):
    """把 HTML 压成"骨架 + 类名"，喂给模型看结构，不吃掉它的上下文预算。"""
    html = re.sub(r'<!--.*?-->', '', html, flags=re.S)
    # 只留标签名和 class，文本保留前 40 字
    def repl(m):
        tag = m.group(1)
        cls = m.group(2) or ''
        cls = ' '.join(c for c in cls.split() if len(c) < 40)[:200]
        return '<%s class="%s">' % (tag, cls)
    s = re.sub(r'<([a-zA-Z][\w-]*)([^>]*\sclass="([^"]*)"[^>]*)?>',
               lambda m: repl(type('M', (), {'group': lambda self, i: (
                   m.group(1) if i == 1 else (m.group(3) if i == 2 else None))})()),
               html)
    s = re.sub(r'\s+', ' ', s)
    return s[:limit]


def read_snippet(path):
    try:
        html = open(os.path.join(COMP, path), encoding='utf-8', errors='replace').read()
    except OSError:
        return ''
    m = re.search(r'<body>(.*?)</body>', html, re.S | re.I)
    body = m.group(1) if m else html
    # 关键词比结构更能区分样式：把用到的颜色/圆角/边框/阴影类名先拎出来
    classes = re.findall(r'class="([^"]*)"', body)
    flat = ' '.join(classes)
    keys = [c for c in dict.fromkeys(flat.split())
            if re.match(r'^(bg|text|border|rounded|shadow|ring|from|via|to|p|px|py|m|mx|my|w|h|'
                        r'grid|flex|gap|dark|hover|sm|md|lg|xl|font|uppercase|tracking)-', c)]
    texts = ' '.join(t.strip() for t in re.findall(r'>([^<>{}]{2,40})<', body) if t.strip())[:120]
    return '关键词：%s\n结构：%s\n文案：%s' % (
        ' '.join(keys)[:420], skeleton(body, 520), texts)


def ask(key, prompt, retries=3):
    payload = {'model': MODEL, 'temperature': 0.2, 'max_tokens': 260,
               'messages': [{'role': 'system', 'content': SYSTEM},
                            {'role': 'user', 'content': prompt}]}
    data = json.dumps(payload).encode('utf-8')
    for i in range(retries):
        req = urllib.request.Request(API, data=data, method='POST')
        req.add_header('Authorization', 'Bearer ' + key)
        req.add_header('Content-Type', 'application/json')
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = json.loads(r.read().decode('utf-8'))
            text = body['choices'][0]['message']['content'].strip()
            text = re.sub(r'^```(?:json)?|```$', '', text, flags=re.M).strip()
            m = re.search(r'\{.*\}', text, re.S)
            if not m:
                return None
            obj = json.loads(m.group(0))
            out = {
                'kind': str(obj.get('kind', '')).strip()[:8],
                'name': str(obj.get('name', '')).strip()[:20],
                'desc': str(obj.get('desc', '')).strip()[:40],
                'tags': [str(t).strip()[:10] for t in (obj.get('tags') or [])][:3],
            }
            return out if out['kind'] or out['desc'] else None
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                sys.exit('GLM 鉴权失败（%s）' % e.code)
            time.sleep(2 ** i + (2 if e.code == 429 else 0))
        except (urllib.error.URLError, OSError, KeyError, ValueError):
            time.sleep(2 ** i)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--sleep', type=float, default=0.4)
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    if not os.path.isfile(MANIFEST):
        sys.exit('没有 vendor/components/manifest.json —— 先跑 tools/extract-snippets.py')
    items = json.load(open(MANIFEST, encoding='utf-8'))['items']
    done = {}
    if os.path.exists(TAGS):
        try:
            done = json.load(open(TAGS, encoding='utf-8'))
        except ValueError:
            done = {}
    todo = [i for i in items if i['id'] not in done]
    if args.limit:
        todo = todo[:args.limit]
    print('片段 %d 个，已编目 %d，本次 %d' % (len(items), len(done), len(todo)))
    if args.dry_run:
        for it in todo[:8]:
            print('  · %-40s %s' % (it['id'], it['categoryName']))
        return 0

    key = load_key()
    if not key:
        sys.exit('没有 ZHIPU_API_KEY —— 写进 ~/.config/mindmap/glm.env')

    ok = bad = 0
    for n, it in enumerate(todo, 1):
        prompt = '类目：%s（%s 族）\n片段：\n%s' % (
            it['categoryName'], it['family'], read_snippet(it['file']))
        res = ask(key, prompt)
        if res:
            res['source'] = it['source']
            res['category'] = it['category']
            done[it['id']] = res
            ok += 1
            print('  ✓ %-42s %s / %s' % (it['id'][:42], res['kind'], res['name']))
        else:
            bad += 1
            print('  ✗ %-42s 没拿到结果' % it['id'][:42])
        if n % 10 == 0 or n == len(todo):
            json.dump(done, open(TAGS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        time.sleep(args.sleep)
    json.dump(done, open(TAGS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n完成 %d，失败 %d；累计 %d 条 → vendor/components/tags.json' % (ok, bad, len(done)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
