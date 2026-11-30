# zujian · 前端组件素材库（自选）

从 GitHub 抓下来的一批**能直接拿来用**的前端东西：CSS 基架、按钮/hover、加载动画、文字特效、
滚动入场、SVG 手绘、背景粒子/WebGL、弹窗提示引导、轮播、表单增强、整页模板。

用法分两半：

1. **看**——本机开一个投票台，`iframe` 里跑的是真代码，不是截图。`←` 不喜欢，`→` 喜欢，
   `Backspace` 撤销，`空格` 跳过。随时关掉，下次打开从没投的那一个继续。
2. **拿**——投票结果统计出来，`净好感` 高的那几类，直接去 `vendor/<id>/` 拷源码走。

## 进度（2026-11-30）

| 轮次 | 内容 | 状态 |
| --- | --- | --- |
| 1 | CSS 框架 / 拟物皮肤 / 按钮特效 / 加载动画，35 个库 | **可以投了**（demo 全过渲染检查） |
| u1 | uiverse 社区组件抽样 108 个，11 类 | **可以投了** |
| 2 | 文字特效 / 滚动入场 / SVG 手绘（17 个 JS 库） | 源码已抓，demo 待写 |
| 3 | 背景粒子 / WebGL / 弹窗提示 / 轮播 / 表单增强（22 个） | 源码已抓，demo 待写 |
| 4 | 整页模板与 Tailwind 组件集（5 个） | 源码已抓，demo 待写 |
| k1 | **从 HyperUI 抽出的 412 个组件片段**（MIT，4 族 × 30 类） | **可以投了**，GLM 已编目 |
| f1 | **字体 197 族**（185 拉丁 + 12 中文，全 OFL/Apache） | **可以投了**，中性白底黑字 |
| f2 | 喜欢的字体 × 5 套配色/底色 | 等 f1 投完再生成（`--palettes 5`） |
| s1 | SVG：29 个免费图源（图标/插画/纹理/加载/logo） | **可以投了** |
| c1 / c2 | 中文字体 30 族 / 6 族 × 5 套配色 | 已投完，见 `docs/字体终选清单.md` |

第 2~4 轮都是要 JS 初始化的库，每个得单独写一小段初始化代码 —— 不能套统一样板，
硬套出来的 demo 是假的（点了不动 / 报错），那种数据比不投还糟。

## 组件片段：从开源仓库抽，不爬网站

网上有种说法是"直接爬网站前端组件更省事"。**爬只省我的工，不省你的风险**：
网页代码默认"保留所有权利"，没有 LICENSE 就没有再分发权，而爬下来的多半是
哈希类名（`.root_a1b2c3`）+ Tailwind 原子类 + 一堆站点级依赖，抽出来既不能商用也难维护。

所以这条路是：**从 MIT 仓库里把已经摆好的示例抽出来**——

```bash
python3 tools/extract-snippets.py            # HyperUI 的 660 个示例 → vendor/components/
npm ... tailwindcss --minify -o vendor/components/tailwind.css   # 用真 Tailwind 生成 css（离线可用）
python3 tools/glm-organize.py                # GLM 给每个片段编目：中文类别/名字/说明/标签
python3 tools/gen-snippet-round.py --round k1 # 排成投票轮
```

- 代码**保持原样**：GLM 只做编目，不改类名 —— 改了长相就变了，而差评会记在设计头上
- 每个片段都可追到 `markmead/hyperui` 的 commit + MIT 许可
- `vendor-scraped/` 这种目录**不进 git**（`.gitignore` 里写着原因）

## 为什么是 iframe 而不是截图

截图会骗人（尺寸、缩放、上下文都不对），而且你明确说过别把图传 GitHub。
`iframe` 里跑的就是仓库里那份文件，你投的喜欢和将来拷走的代码是同一个东西。

## 跑起来

```bash
python3 dev/vote_server.py                 # 默认 http://127.0.0.1:8789
```

三个入口，按想投的东西选：

| 投什么 | 地址 |
| --- | --- |
| 第 1 轮：CSS 框架 / 拟物皮肤 / 按钮特效 / 加载动画（35 个库） | `http://127.0.0.1:8789/preview/vote.html?round=1` |
| uiverse 社区组件（108 个，11 类） | `http://127.0.0.1:8789/preview/vote.html?round=u1` |
| 只投 uiverse 的按钮这一类（控制变量：一次只比同类） | `...?round=u1&cat=Buttons` |
| 字体 197 族（185 拉丁 + 12 中文），中性配色 | `http://127.0.0.1:8789/preview/vote.html?round=f1` |
| 组件片段 412 个（HyperUI 抽出，按族分组） | `http://127.0.0.1:8789/preview/vote.html?round=k1` |
| 只看应用后台那族（控制变量：同族可比） | `...?round=k1&cat=application` |

按键：`←` 不喜欢 · `→` 喜欢 · `Backspace` 撤销 · `空格` 跳过 · `p` 暂停。

投票日志追加写 `out/votes-r<轮次>.jsonl`，每投一次立即 fsync —— 断电也不丢。
关了浏览器、关了机、隔天回来，打开同一个地址就从**没投过的第一个**接着来。
`out/` 里的日志是**真凭据**，进 git，别删。

## 统计

```bash
python3 tools/analyze-votes.py --round 1        # → docs/统计-r1.md + out/stats-r1.json
python3 tools/analyze-votes.py --round u1
```

## 自检（改完 demo 一定要跑）

```bash
python3 tools/check-demos.py --round 1 --deep   # 每个页面引用的资源是不是都取得到
node    tools/verify-render.js --round 1        # 真 Chrome 渲染：报错 / 空白 / 样式没生效
node    tools/smoke.js --round 1                # 投票台本身能不能用
```

`verify-render.js` 的"样式没生效"是拿**同样 markup 但不加载库 css** 的页面当对照组比的：
指纹一样就说明库的样式根本没起作用 —— 这种 demo 在投票台上看起来像"这个库很丑"，
其实是我把路径写错了。不能让它污染投票数据。

## 目录

| 路径 | 是什么 |
| --- | --- |
| `catalog.json` | 源清单：80 个仓库，id / 类别 / 许可 / 预览方式 |
| `tools/verify-catalog.py` | 校验每个仓库真的存在（走 git 协议，不吃 GitHub API 限额） |
| `tools/fetch.py` | 浅克隆 + 镜像兜底 + 剪裁（去 .git / node_modules / 大图 / 视频 / 大字体）+ 许可识别；`--relint` 只重跑许可识别 |
| `tools/gen-demos.py` | 生成统一样板 demo（控制变量的核心：同一份 markup，只换库） |
| `tools/gen-uiverse.py` | 从 3802 个社区组件里等距抽样，生成一轮清单 |
| `tools/analyze-votes.py` | 统计净好感 / 分类均值 / 许可分布 |
| `tools/check-demos.py` | 静态检查：页面引用的资源是否都 200 |
| `tools/verify-render.js` | 真 Chrome 渲染检查：报错 / 空白 / 样式没生效 / 裂图 |
| `tools/smoke.js` | 投票台冒烟测试（只读，不会污染真日志） |
| `dev/vote_server.py` | 投票日志服务，只用标准库 |
| `preview/vote.html` | 投票台 |
| `vendor/<id>/` | 剪裁后的源码，**唯一可直接再分发的东西** |
| `demos/<id>.html` | 生成出来的统一样板 |
| `out/votes-r*.jsonl` | 投票日志 |
| `docs/统计-r*.md` | 给人看的结论 |
| `docs/许可清单.md` | 哪些能直接商用（脚本生成） |
| `docs/未收录与许可坑.md` | 查过但没收、或收录了但许可有坑的库 |

## 推到 GitHub

远端已经配好：`git@github.com:foweh/zujian.git`（走 SSH 密钥，不用 token）。

仓库还没建的时候，先建一个空仓库再推 —— **建的时候不要勾选 README / .gitignore / license**，
否则远端会先有一个提交，推不上去：

1. 打开 https://github.com/new ，名字填 `zujian`，选 Public，什么都不勾，Create
2. 然后：

```bash
git remote add origin git@github.com:foweh/zujian.git   # 已经加过了就跳过
git push -u origin main
```

仓库里**没有图片**（投票是 iframe 实时渲染，不需要截图），74MB 全是可读的源码 + 统计。

## 许可

抓取时读每个仓库的 `LICENSE` 自动归类：

- `permissive`（MIT / Apache-2.0 / ISC / BSD / CC0 / Unlicense）→ 可商用，推荐拿走
- `copyleft`（GPL / AGPL）→ **能用但有传染性**，投票台会打角标
- `unknown` → 没找到许可文件，自己判断

权威表在 `vendor/manifest.json`，`catalog.json` 里的 `license_hint` 只是抓取前的猜测。

## 控制变量

照 `~/Projects/reasonix-playbook/experience/EXP-0010-设计筛选要隔离变量.md`：
一批里同时改两个维度，投出来的结论必然错。所以：

- 同一轮只比一个类别（例如第 1 轮全是"纯 CSS 基架"）
- 每个库用完全相同的样板 markup（按钮 / 输入 / 卡片 / 徽章 / 表格 / tab），同画布同背景
- 特效类共用同一触发方式（进入后 1.5 秒自动演示一次）
