#!/usr/bin/env python3
"""让 GLM 给每个素材写一句人话说明 + 三个标签，结果落 tools/tags.json。

为什么要它：投票台的标题现在只有仓库名（`tabler-icons`、`zcoolkuaile`），
投的时候看不出"这是什么东西、什么风格"。等 200 个字体铺完就更看不出来了。
GLM-4-Flash 免费，用它在后台慢慢补，一次只花几百 token。

约束（都是踩过的）：
- 只走免费模型 `glm-4-flash`，别的模型按量计费；
- 结果落盘幂等，断了重跑不会重复问；
- 一次一个请求 + 间隔，被限流就退避，不并发轰；
- key 从 ~/.config/mindmap/glm.env 或环境变量读，**不接受命令行传 key**（EXP-0012）。

用法：
    python3 tools/glm-tag.py --limit 20        # 先跑 20 个看看效果
    python3 tools/glm-tag.py                   # 补齐所有（可后台跑）
    python3 tools/glm-tag.py --dry-run         # 只打印会问什么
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
TAGS = os.path.join(ROOT, 'tools', 'tags.json')
KEY_FILES = [os.path.expanduser('~/.config/mindmap/glm.env'),
             os.path.expanduser('~/.config/zhipu-glm.env')]
API = 'https://open.bigmodel.cn/api/paas/v4/chat/completions'
MODEL = 'glm-4-flash'

SYSTEM = ('你是前端素材目录编辑。给用户一段素材的元信息，你只输出一行 JSON：'
          '{"desc":"不超过22个汉字的一句话，说清它是什么、什么风格","tags":["中文标签","中文标签","中文标签"]}。'
          '不要解释，不要代码块，不要多余字段。')


def load_key():
    for p in KEY_FILES:
        if not os.path.isfile(p):
            continue
        for line in open(p, encoding='utf-8'):
            line = line.strip()
            if line.startswith('ZHIPU_API_KEY='):
                return line.split('=', 1)[1].strip().strip('"\'')
    return os.environ.get('ZHIPU_API_KEY')


def collect():
    """汇总所有素材：kind / id / 给模型看的原始元信息。"""
    out = []
    try:
        comp = json.load(open(os.path.join(ROOT, 'vendor', 'manifest.json'), encoding='utf-8'))['items']
        cat = {i['id']: i for i in
               json.load(open(os.path.join(ROOT, 'catalog.json'), encoding='utf-8'))['items']}
        for iid, rec in comp.items():
            if rec.get('status') != 'ok' or iid not in cat:
                continue
            out.append({'kind': 'component', 'id': iid,
                        'raw': '%s ｜ 类别 %s ｜ 备注 %s' % (
                            rec.get('repo', ''), cat[iid]['category'], cat[iid].get('note', ''))})
    except (OSError, ValueError, KeyError):
        pass
    try:
        fonts = json.load(open(os.path.join(ROOT, 'vendor-fonts', 'manifest.json'), encoding='utf-8'))['items']
        for fid, rec in fonts.items():
            if rec.get('status') != 'ok':
                continue
            out.append({'kind': 'font', 'id': fid,
                        'raw': '字体 %s ｜ 类别 %s ｜ 设计师 %s' % (
                            rec.get('name') or fid, rec.get('category'), rec.get('designer', ''))})
    except (OSError, ValueError, KeyError):
        pass
    try:
        svgs = json.load(open(os.path.join(ROOT, 'vendor-svg', 'manifest.json'), encoding='utf-8'))['items']
        for sid, rec in svgs.items():
            if rec.get('status') != 'ok':
                continue
            out.append({'kind': 'svg', 'id': sid,
                        'raw': 'SVG 图源 %s ｜ 类型 %s ｜ %d 个 ｜ 备注 %s' % (
                            rec.get('repo'), rec.get('kind'), rec.get('svg_count', 0),
                            rec.get('catalog_note', ''))})
    except (OSError, ValueError, KeyError):
        pass
    return out


def ask(key, raw, retries=3):
    payload = {
        'model': MODEL,
        'messages': [{'role': 'system', 'content': SYSTEM},
                     {'role': 'user', 'content': raw}],
        'temperature': 0.3,
        'max_tokens': 200,
    }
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
            desc = str(obj.get('desc', '')).strip()[:40]
            tags = [str(t).strip()[:12] for t in (obj.get('tags') or [])][:3]
            if not desc:
                return None
            return {'desc': desc, 'tags': tags}
        except urllib.error.HTTPError as e:
            wait = 2 ** i + (2 if e.code == 429 else 0)
            if e.code in (401, 403):
                sys.exit('GLM 鉴权失败（%s）：key 不对或没权限' % e.code)
            time.sleep(wait)
        except (urllib.error.URLError, OSError, KeyError, ValueError):
            time.sleep(2 ** i)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--sleep', type=float, default=0.4)
    args = ap.parse_args()

    key = load_key()
    if not key and not args.dry_run:
        sys.exit('没有 ZHIPU_API_KEY —— 把它写进 ~/.config/mindmap/glm.env（一行 ZHIPU_API_KEY=...）')

    done = {}
    if os.path.exists(TAGS):
        try:
            done = json.load(open(TAGS, encoding='utf-8'))
        except ValueError:
            done = {}

    todo = [x for x in collect() if x['id'] not in done]
    if args.limit:
        todo = todo[:args.limit]
    print('素材 %d 个，已标注 %d，本次待标注 %d' % (
        len(collect()), len(done), len(todo)))
    if args.dry_run:
        for x in todo[:10]:
            print('  · [%s] %-20s %s' % (x['kind'], x['id'], x['raw'][:70]))
        return 0

    ok = bad = 0
    for i, x in enumerate(todo, 1):
        res = ask(key, x['raw'])
        if res:
            done[x['id']] = dict(res, kind=x['kind'])
            ok += 1
            print('  ✓ %-20s %s  [%s]' % (x['id'], res['desc'], '/'.join(res['tags'])))
        else:
            bad += 1
            print('  ✗ %-20s 没拿到结果' % x['id'])
        if i % 5 == 0 or i == len(todo):
            json.dump(done, open(TAGS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        time.sleep(args.sleep)
    json.dump(done, open(TAGS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n完成 %d，失败 %d；累计 %d 条 → tools/tags.json' % (ok, bad, len(done)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
