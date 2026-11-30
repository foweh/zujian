#!/usr/bin/env python3
"""建 GitHub 仓库 + 首次推送。token 从文件读，不从命令行参数读（别让它进 shell 历史和日志）。

准备：把新 token 粘进 ~/.config/zujian-github-token（classic token，勾 repo 就够），
然后 `chmod 600` 它。当前那个 ~/Desktop/.../GitHub-TOKEN.txt 里的已经失效（401）。

用法：
    python3 tools/github-init.py                 # 建仓（public）+ push -u origin main
    python3 tools/github-init.py --private       # 建成私有
    python3 tools/github-init.py --check         # 只验证 token 和仓库状态，不改任何东西
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

TOKEN_FILE = os.path.expanduser('~/.config/zujian-github-token')
API = 'https://api.github.com'


def token():
    if not os.path.isfile(TOKEN_FILE):
        sys.exit('没有 %s —— 先把 token 粘进去（一行，别加引号）' % TOKEN_FILE)
    t = open(TOKEN_FILE, encoding='utf-8').read().strip()
    if not t:
        sys.exit('%s 是空的' % TOKEN_FILE)
    mode = oct(os.stat(TOKEN_FILE).st_mode & 0o777)
    if mode != '0o600':
        print('⚠ %s 权限是 %s，建议 chmod 600' % (TOKEN_FILE, mode))
    return t


def call(path, method='GET', payload=None, tok=None):
    data = json.dumps(payload).encode('utf-8') if payload is not None else None
    req = urllib.request.Request(API + path, data=data, method=method)
    req.add_header('Authorization', 'token ' + tok)
    req.add_header('Accept', 'application/vnd.github+json')
    if data:
        req.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode('utf-8')
            return r.status, (json.loads(body) if body else {})
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', 'replace')
        try:
            return e.code, json.loads(body)
        except ValueError:
            return e.code, {'message': body[:200]}
    except urllib.error.URLError as e:
        sys.exit('连不上 GitHub API：%s' % e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', default='zujian')
    ap.add_argument('--private', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--desc', default='前端组件/动画/特效素材库 + 左右键投票筛选闭环')
    args = ap.parse_args()

    tok = token()
    code, me = call('/user', tok=tok)
    if code != 200:
        sys.exit('token 不可用（HTTP %s）：%s' % (code, me.get('message')))
    owner = me['login']
    print('token 属于 %s，scopes 相关头已省略；仓库目标 %s/%s' % (owner, owner, args.name))

    code, repo = call('/repos/%s/%s' % (owner, args.name), tok=tok)
    if code == 200:
        print('仓库已存在：%s（visibility=%s, size=%s KB）'
              % (repo['html_url'], repo.get('visibility'), repo.get('size')))
    elif code == 404:
        if args.check:
            print('仓库还没建（--check 模式，不创建）')
            return 0
        code, repo = call('/user/repos', 'POST', {
            'name': args.name, 'private': args.private, 'description': args.desc,
            'has_issues': True, 'has_wiki': False, 'auto_init': False,
        }, tok=tok)
        if code not in (200, 201):
            sys.exit('建仓失败（HTTP %s）：%s' % (code, repo.get('message')))
        print('已建仓库：%s' % repo['html_url'])
    else:
        sys.exit('查询仓库失败（HTTP %s）：%s' % (code, repo.get('message')))

    if args.check:
        return 0

    ssh = 'git@github.com:%s/%s.git' % (owner, args.name)
    subprocess.run(['git', 'remote', 'remove', 'origin'], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    subprocess.run(['git', 'remote', 'add', 'origin', ssh], check=True)
    print('远端 = %s（走 SSH，不用 token）' % ssh)
    r = subprocess.run(['git', 'push', '-u', 'origin', 'main'])
    if r.returncode != 0:
        sys.exit('push 失败，看上面 git 的报错')
    print('已推送：%s' % repo['html_url'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
