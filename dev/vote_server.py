#!/usr/bin/env python3
"""投票日志服务 —— 只做两件事：把页面喂给浏览器，把每一次投票追加进 jsonl。

为什么要有服务：浏览器不能直接写文件。有了它，投票结果就是磁盘上的真凭据，
关浏览器、关电脑、隔天回来都不丢，页面启动时从日志回读决定从哪一张接着投。

用法：
    python3 dev/vote_server.py                # http://127.0.0.1:8789/preview/vote.html?round=1
    python3 dev/vote_server.py --port 9000

日志：out/votes-r<轮次>.jsonl，一行一条，追加 + fsync：
    {"ts":"2026-11-30T19:01:02","id":"bulma","vote":"like","ms":3120,"index":4,"round":1}

只用标准库。
"""
import argparse
import json
import os
import posixpath
import sys
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VALID_VOTES = ('like', 'dislike', 'undo', 'skip')


def log_path(round_no=None):
    if str(round_no) in ('None', '', '1'):
        return os.path.join(ROOT, 'out', 'votes-r1.jsonl')
    return os.path.join(ROOT, 'out', 'votes-r%s.jsonl' % round_no)


def ensure(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.exists(path):
        open(path, 'a', encoding='utf-8').close()


def read_votes(round_no=None):
    path = log_path(round_no)
    ensure(path)
    out = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def append_vote(rec):
    path = log_path(rec.get('round'))
    ensure(path)
    with open(path, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        f.flush()
        os.fsync(f.fileno())


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        # 改完 demo 立刻能看到，不用清缓存
        if self.path.startswith(('/demos', '/vendor', '/preview')):
            self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def do_GET(self):
        path = self.path.split('?')[0]
        if path == '/api/votes':
            rnd = parse_qs(urlparse(self.path).query).get('round', [None])[0]
            return self._json(200, {'round': rnd, 'votes': read_votes(rnd),
                                    'log': os.path.relpath(log_path(rnd), ROOT)})
        if path == '/':
            self.send_response(302)
            self.send_header('Location', '/preview/vote.html?round=1')
            self.end_headers()
            return
        return super().do_GET()

    def do_POST(self):
        if self.path.split('?')[0] != '/api/vote':
            return self.send_error(404)
        try:
            n = int(self.headers.get('Content-Length') or 0)
            data = json.loads((self.rfile.read(n) if n else b'{}').decode('utf-8') or '{}')
        except Exception as e:
            return self._json(400, {'ok': False, 'error': 'bad json: %s' % e})

        vote = str(data.get('vote', ''))
        if vote not in VALID_VOTES:
            return self._json(400, {'ok': False, 'error': 'vote 必须是 %s 之一' % (VALID_VOTES,)})
        iid = str(data.get('id', ''))
        if not iid:
            return self._json(400, {'ok': False, 'error': 'id 必填'})

        rec = {
            'ts': time.strftime('%Y-%m-%dT%H:%M:%S'),
            'id': iid,
            'vote': vote,
            'round': data.get('round'),
            'index': data.get('index'),
            'ms': data.get('ms'),          # 停留时长，用来识别"手滑连按"
        }
        append_vote(rec)
        return self._json(200, {'ok': True, 'record': rec})

    def log_message(self, fmt, *args):
        msg = str(args[0]) if args else ''
        if '/api/' in msg:
            sys.stderr.write('[vote] %s %s\n' % (self.command, msg))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8789)
    ap.add_argument('--host', default='127.0.0.1')
    args = ap.parse_args()

    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print('投票台：http://%s:%d/preview/vote.html?round=1' % (args.host, args.port))
    print('日志：out/votes-r<轮次>.jsonl（每投一次立即落盘）')
    print('←  不喜欢    →  喜欢    Backspace 撤销    空格 跳过    p 暂停')
    print('Ctrl+C 停止（已投的都在磁盘上，丢不了）')
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print('\n已停止')


if __name__ == '__main__':
    main()
