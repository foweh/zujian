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


def real_ip(host='api.github.com'):
    """拿 GitHub 的真实 IP。

    这台机器开着 SteamTools（Watt Toolkit）加速：/etc/hosts 把 api.github.com
    指到 127.0.0.1:443，由它做中间人重签证书（issuer=SteamTools Certificate）。
    curl / python 的 CA 不认那张自签证书，所以 SSL 校验必然失败。
    正确绕法不是 -k（那等于把 token 交给中间人还不验身份），而是问公共 DNS 要真 IP
    再 --resolve 直连 —— 拿到的是 GitHub 真证书，照样能验。
    """
    try:
        with urllib.request.urlopen(
                'https://dns.alidns.com/resolve?name=%s&type=A' % host, timeout=15) as r:
            data = json.loads(r.read().decode('utf-8'))
        for a in data.get('Answer', []):
            if a.get('type') == 1:
                return a['data']
    except Exception:
        pass
    return None


def call(path, method='GET', payload=None, tok=None):
    ip = real_ip()
    args = ['curl', '-sS', '--max-time', '40']
    if ip:
        args += ['--resolve', 'api.github.com:443:%s' % ip]
    args += ['-X', method, API + path,
             '-H', 'Authorization: token ' + tok,
             '-H', 'Accept: application/vnd.github+json',
             '-w', '\n%{http_code}']
    if payload is not None:
        args += ['-H', 'Content-Type: application/json', '--data-binary', json.dumps(payload)]
    r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        sys.exit('调 GitHub API 失败：%s' % r.stderr.strip()[:300])
    body, _, code = r.stdout.rpartition('\n')
    try:
        return int(code), (json.loads(body) if body.strip() else {})
    except ValueError:
        return int(code or 0), {'message': body[:300]}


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
