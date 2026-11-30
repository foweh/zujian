# -*- coding: utf-8 -*-
"""各库的 demo 规格。

控制变量的做法：**内容一模一样**，只有 class 写法按各库的用法来。
classless 的库直接用 DEFAULT_HTML；有自己组件语法的库写一个 adapter，
但渲染的标题/段落/表单/按钮/卡片/表格条目/字段名一个字都不改。

SPECS[id] 的键：
  preview     uniform / effects / custom（不给就用 catalog 里的）
  css         主样式候选（按顺序找，支持通配），不写就用 '<id>.css' 那一套默认
  html        uniform 的正文
  selector_re effects：从 CSS 里抽类名的正则（要有一个捕获组）
  tag/inner/base_class/cap   effects 的渲染细节
"""

# ---------------------------------------------------------------- 固定内容

DEFAULT_HTML = """<h1>Nordic Notes</h1>
<p class="zj-tag">同一份内容 · 只换样式库</p>
<p>这是一段正文，用来比较行高、字距、段间距。链接在这里：<a href="#">一个链接</a>。</p>

<h2>表单</h2>
<label class="zj-label" for="zj-text">文本</label>
<input id="zj-text" type="text" placeholder="输入点什么">
<label class="zj-label" for="zj-sel">下拉</label>
<select id="zj-sel"><option>选项一</option><option>选项二</option></select>
<label class="zj-label"><input type="checkbox" checked> 记住我</label>

<div class="zj-row">
  <button type="button">主要按钮</button>
  <button type="button">次要按钮</button>
  <button type="button" disabled>禁用</button>
</div>

<h2>内容块</h2>
<section>
  <h3>卡片标题</h3>
  <p>卡片正文，一句话就够。</p>
</section>

<h2>表格</h2>
<table class="zj-table">
  <thead><tr><th>名称</th><th>数量</th><th>状态</th></tr></thead>
  <tbody>
    <tr><td>松木</td><td>12</td><td>在库</td></tr>
    <tr><td>白蜡</td><td>3</td><td>缺货</td></tr>
  </tbody>
</table>
<blockquote><p>引用块，看缩进和左边线。</p></blockquote>
<p><code>inline code</code> 与 <strong>加粗</strong> 的对比。</p>
"""


def page(body):
    return body


# ---------------------------------------------------------------- 语义类库（写各自 class）

CHOTA = """<h1>Nordic Notes</h1>
<p class="zj-tag">同一份内容 · 只换样式库</p>
<p>这是一段正文，用来比较行高、字距、段间距。链接在这里：<a href="#">一个链接</a>。</p>

<div class="card">
  <header><h3>卡片标题</h3></header>
  <p>卡片正文，一句话就够。</p>
  <footer><span class="tag">标签</span></footer>
</div>

<h2>表单</h2>
<label for="zj-text">文本</label>
<input id="zj-text" type="text" placeholder="输入点什么">
<label for="zj-sel">下拉</label>
<select id="zj-sel"><option>选项一</option><option>选项二</option></select>
<label><input type="checkbox" checked> 记住我</label>

<div class="zj-row">
  <button class="button-primary">主要按钮</button>
  <button>次要按钮</button>
  <button disabled>禁用</button>
</div>

<table class="striped">
  <thead><tr><th>名称</th><th>数量</th><th>状态</th></tr></thead>
  <tbody><tr><td>松木</td><td>12</td><td>在库</td></tr><tr><td>白蜡</td><td>3</td><td>缺货</td></tr></tbody>
</table>
"""

MILLIGRAM = """<h1>Nordic Notes</h1>
<p class="zj-tag">同一份内容 · 只换样式库</p>
<p>这是一段正文，用来比较行高、字距、段间距。链接在这里：<a href="#">一个链接</a>。</p>

<h2>表单</h2>
<label for="zj-text">文本</label>
<input id="zj-text" type="text" placeholder="输入点什么">
<label for="zj-sel">下拉</label>
<select id="zj-sel"><option>选项一</option><option>选项二</option></select>
<label><input type="checkbox" checked> 记住我</label>

<div class="zj-row">
  <button class="button">主要按钮</button>
  <button class="button button-outline">次要按钮</button>
  <button class="button button-clear">禁用</button>
</div>

<div class="row">
  <div class="column"><h3>卡片标题</h3><p>卡片正文，一句话就够。</p></div>
  <div class="column"><h3>卡片标题</h3><p>卡片正文，一句话就够。</p></div>
</div>

<table>
  <thead><tr><th>名称</th><th>数量</th><th>状态</th></tr></thead>
  <tbody><tr><td>松木</td><td>12</td><td>在库</td></tr><tr><td>白蜡</td><td>3</td><td>缺货</td></tr></tbody>
</table>
"""

SKELETON = """<h1>Nordic Notes</h1>
<p class="zj-tag">同一份内容 · 只换样式库</p>
<p>这是一段正文，用来比较行高、字距、段间距。链接在这里：<a href="#">一个链接</a>。</p>

<div class="row">
  <div class="one-half column"><h3>卡片标题</h3><p>卡片正文，一句话就够。</p></div>
  <div class="one-half column"><h3>卡片标题</h3><p>卡片正文，一句话就够。</p></div>
</div>

<h2>表单</h2>
<label for="zj-text">文本</label>
<input class="u-full-width" id="zj-text" type="text" placeholder="输入点什么">
<label for="zj-sel">下拉</label>
<select class="u-full-width" id="zj-sel"><option>选项一</option><option>选项二</option></select>
<label><input type="checkbox" checked> 记住我</label>

<div class="zj-row">
  <button class="button-primary">主要按钮</button>
  <button>次要按钮</button>
  <button disabled>禁用</button>
</div>

<table class="u-full-width">
  <thead><tr><th>名称</th><th>数量</th><th>状态</th></tr></thead>
  <tbody><tr><td>松木</td><td>12</td><td>在库</td></tr><tr><td>白蜡</td><td>3</td><td>缺货</td></tr></tbody>
</table>
"""

SPECTRE = """<h1>Nordic Notes</h1>
<p class="zj-tag">同一份内容 · 只换样式库</p>
<p>这是一段正文，用来比较行高、字距、段间距。链接在这里：<a href="#">一个链接</a>。</p>

<div class="columns">
  <div class="column col-6"><div class="card"><div class="card-header"><h3 class="card-title">卡片标题</h3></div><div class="card-body">卡片正文，一句话就够。</div></div></div>
  <div class="column col-6"><div class="card"><div class="card-header"><h3 class="card-title">卡片标题</h3></div><div class="card-body">卡片正文，一句话就够。</div></div></div>
</div>

<h2>表单</h2>
<div class="form-group"><label class="form-label" for="zj-text">文本</label>
<input class="form-input" id="zj-text" type="text" placeholder="输入点什么"></div>
<div class="form-group"><label class="form-label" for="zj-sel">下拉</label>
<select class="form-select" id="zj-sel"><option>选项一</option><option>选项二</option></select></div>
<label class="form-checkbox"><input type="checkbox" checked><i class="form-icon"></i> 记住我</label>

<div class="zj-row">
  <button class="btn btn-primary">主要按钮</button>
  <button class="btn">次要按钮</button>
  <button class="btn" disabled>禁用</button>
  <span class="chip">标签</span>
</div>

<table class="table">
  <thead><tr><th>名称</th><th>数量</th><th>状态</th></tr></thead>
  <tbody><tr><td>松木</td><td>12</td><td>在库</td></tr><tr><td>白蜡</td><td>3</td><td>缺货</td></tr></tbody>
</table>
"""

BULMA = """<h1 class="title">Nordic Notes</h1>
<p class="zj-tag">同一份内容 · 只换样式库</p>
<p>这是一段正文，用来比较行高、字距、段间距。链接在这里：<a href="#">一个链接</a>。</p>

<div class="columns">
  <div class="column"><div class="card"><div class="card-content"><h3 class="title is-5">卡片标题</h3><p>卡片正文，一句话就够。</p><span class="tag">标签</span></div></div></div>
  <div class="column"><div class="card"><div class="card-content"><h3 class="title is-5">卡片标题</h3><p>卡片正文，一句话就够。</p><span class="tag">标签</span></div></div></div>
</div>

<h2 class="subtitle">表单</h2>
<div class="field"><label class="label">文本</label><div class="control"><input class="input" type="text" placeholder="输入点什么"></div></div>
<div class="field"><label class="label">下拉</label><div class="control"><div class="select"><select><option>选项一</option><option>选项二</option></select></div></div></div>
<div class="field"><label class="checkbox"><input type="checkbox" checked> 记住我</label></div>

<div class="buttons">
  <button class="button is-primary">主要按钮</button>
  <button class="button">次要按钮</button>
  <button class="button" disabled>禁用</button>
</div>

<table class="table is-fullwidth">
  <thead><tr><th>名称</th><th>数量</th><th>状态</th></tr></thead>
  <tbody><tr><td>松木</td><td>12</td><td>在库</td></tr><tr><td>白蜡</td><td>3</td><td>缺货</td></tr></tbody>
</table>
"""

PURE = """<h1>Nordic Notes</h1>
<p class="zj-tag">同一份内容 · 只换样式库</p>
<p>这是一段正文，用来比较行高、字距、段间距。链接在这里：<a href="#">一个链接</a>。</p>

<form class="pure-form pure-form-stacked">
  <fieldset>
    <label for="zj-text">文本</label>
    <input id="zj-text" type="text" placeholder="输入点什么">
    <label for="zj-sel">下拉</label>
    <select id="zj-sel"><option>选项一</option><option>选项二</option></select>
    <label class="pure-checkbox"><input type="checkbox" checked> 记住我</label>
  </fieldset>
</form>

<div class="zj-row">
  <button class="pure-button pure-button-primary">主要按钮</button>
  <button class="pure-button">次要按钮</button>
  <button class="pure-button pure-button-disabled">禁用</button>
</div>

<div class="pure-g">
  <div class="pure-u-1-2"><h3>卡片标题</h3><p>卡片正文，一句话就够。</p></div>
  <div class="pure-u-1-2"><h3>卡片标题</h3><p>卡片正文，一句话就够。</p></div>
</div>

<table class="pure-table pure-table-horizontal">
  <thead><tr><th>名称</th><th>数量</th><th>状态</th></tr></thead>
  <tbody><tr><td>松木</td><td>12</td><td>在库</td></tr><tr><td>白蜡</td><td>3</td><td>缺货</td></tr></tbody>
</table>
"""

UIKIT = """<h1 class="uk-h2">Nordic Notes</h1>
<p class="zj-tag">同一份内容 · 只换样式库</p>
<p>这是一段正文，用来比较行高、字距、段间距。链接在这里：<a href="#">一个链接</a>。</p>

<div class="uk-grid-small uk-child-width-1-2" uk-grid>
  <div><div class="uk-card uk-card-default uk-card-body"><h3 class="uk-card-title">卡片标题</h3><p>卡片正文，一句话就够。</p><span class="uk-label">标签</span></div></div>
  <div><div class="uk-card uk-card-default uk-card-body"><h3 class="uk-card-title">卡片标题</h3><p>卡片正文，一句话就够。</p><span class="uk-label">标签</span></div></div>
</div>

<h2>表单</h2>
<label class="uk-form-label" for="zj-text">文本</label>
<input class="uk-input" id="zj-text" type="text" placeholder="输入点什么">
<label class="uk-form-label" for="zj-sel">下拉</label>
<select class="uk-select" id="zj-sel"><option>选项一</option><option>选项二</option></select>
<label><input class="uk-checkbox" type="checkbox" checked> 记住我</label>

<div class="zj-row">
  <button class="uk-button uk-button-primary">主要按钮</button>
  <button class="uk-button uk-button-default">次要按钮</button>
  <button class="uk-button uk-button-default" disabled>禁用</button>
</div>

<table class="uk-table uk-table-divider">
  <thead><tr><th>名称</th><th>数量</th><th>状态</th></tr></thead>
  <tbody><tr><td>松木</td><td>12</td><td>在库</td></tr><tr><td>白蜡</td><td>3</td><td>缺货</td></tr></tbody>
</table>
"""

TACHYONS = """<h1 class="f2 fw6 dark-gray">Nordic Notes</h1>
<p class="zj-tag">同一份内容 · 只换样式库</p>
<p class="lh-copy measure dark-gray">这是一段正文，用来比较行高、字距、段间距。链接在这里：<a class="link blue underline" href="#">一个链接</a>。</p>

<div class="cf">
  <div class="fl w-50 pr2"><div class="ba b--black-10 pa3 br2"><h3 class="f5 mt0">卡片标题</h3><p class="lh-copy mv0">卡片正文，一句话就够。</p></div></div>
  <div class="fl w-50 pl2"><div class="ba b--black-10 pa3 br2"><h3 class="f5 mt0">卡片标题</h3><p class="lh-copy mv0">卡片正文，一句话就够。</p></div></div>
</div>

<h2 class="f4 mt4">表单</h2>
<label class="db f6 gray mb1" for="zj-text">文本</label>
<input class="input-reset ba b--black-20 pa2 mb3 w-100 br2" id="zj-text" type="text" placeholder="输入点什么">
<label class="db f6 gray mb1" for="zj-sel">下拉</label>
<select class="ba b--black-20 pa2 mb3 w-100 br2" id="zj-sel"><option>选项一</option><option>选项二</option></select>
<label class="f6"><input class="mr2" type="checkbox" checked> 记住我</label>

<div class="mt3">
  <button class="f6 link dim br2 ph3 pv2 mb2 dib white bg-dark-blue bn">主要按钮</button>
  <button class="f6 link dim br2 ph3 pv2 mb2 dib dark-blue bg-white ba b--black-20">次要按钮</button>
  <button class="f6 br2 ph3 pv2 mb2 dib gray bg-near-white bn" disabled>禁用</button>
</div>

<table class="f6 w-100 mt3" cellspacing="0">
  <thead><tr class="bb b--black-20 tl"><th class="pv2">名称</th><th class="pv2">数量</th><th class="pv2">状态</th></tr></thead>
  <tbody><tr class="bb b--black-10"><td class="pv2">松木</td><td class="pv2">12</td><td class="pv2">在库</td></tr>
  <tr class="bb b--black-10"><td class="pv2">白蜡</td><td class="pv2">3</td><td class="pv2">缺货</td></tr></tbody>
</table>
"""

PRIMER = """<h1>Nordic Notes</h1>
<p class="zj-tag">同一份内容 · 只换样式库</p>
<p>这是一段正文，用来比较行高、字距、段间距。链接在这里：<a href="#">一个链接</a>。</p>

<label for="zj-text">文本</label>
<input class="form-control" id="zj-text" type="text" placeholder="输入点什么">
<label for="zj-sel">下拉</label>
<select class="form-select" id="zj-sel"><option>选项一</option><option>选项二</option></select>
<label><input type="checkbox" checked> 记住我</label>

<div class="zj-row">
  <button class="btn btn-primary">主要按钮</button>
  <button class="btn">次要按钮</button>
  <button class="btn" disabled>禁用</button>
  <span class="Label Label--accent">标签</span>
</div>

<div class="Box">
  <div class="Box-header"><h3 class="Box-title">卡片标题</h3></div>
  <div class="Box-body">卡片正文，一句话就够。</div>
</div>

<table>
  <thead><tr><th>名称</th><th>数量</th><th>状态</th></tr></thead>
  <tbody><tr><td>松木</td><td>12</td><td>在库</td></tr><tr><td>白蜡</td><td>3</td><td>缺货</td></tr></tbody>
</table>
"""

WIN98 = """<div class="window" style="max-width:none">
  <div class="title-bar">
    <div class="title-bar-text">Nordic Notes</div>
    <div class="title-bar-controls"><button aria-label="Minimize"></button><button aria-label="Maximize"></button><button aria-label="Close"></button></div>
  </div>
  <div class="window-body">
    <p class="zj-tag">同一份内容 · 只换样式库</p>
    <p>这是一段正文，用来比较行高、字距、段间距。</p>
    <div class="field-row-stacked" style="width:100%">
      <label for="zj-text">文本</label><input id="zj-text" type="text" placeholder="输入点什么">
    </div>
    <div class="field-row-stacked" style="width:100%">
      <label for="zj-sel">下拉</label><select id="zj-sel"><option>选项一</option><option>选项二</option></select>
    </div>
    <div class="field-row"><input id="zj-cb" type="checkbox" checked><label for="zj-cb">记住我</label></div>
    <div class="field-row" style="justify-content:flex-end;gap:6px">
      <button>主要按钮</button><button>次要按钮</button><button disabled>禁用</button>
    </div>
    <fieldset><legend>卡片标题</legend><p>卡片正文，一句话就够。</p></fieldset>
    <table>
      <thead><tr><th>名称</th><th>数量</th><th>状态</th></tr></thead>
      <tbody><tr><td>松木</td><td>12</td><td>在库</td></tr><tr><td>白蜡</td><td>3</td><td>缺货</td></tr></tbody>
    </table>
  </div>
  <div class="status-bar"><p class="status-bar-field">就绪</p><p class="status-bar-field">12 项</p></div>
</div>
"""

NES = """<section class="nes-container with-title">
  <p class="title">Nordic Notes</p>
  <p class="zj-tag">同一份内容 · 只换样式库</p>
  <p>这是一段正文，用来比较行高、字距、段间距。</p>
  <div class="nes-field"><label for="zj-text">文本</label><input type="text" id="zj-text" class="nes-input" placeholder="输入点什么"></div>
  <div class="nes-field"><label for="zj-sel">下拉</label>
    <div class="nes-select"><select id="zj-sel"><option>选项一</option><option>选项二</option></select></div></div>
  <label style="display:block;margin:12px 0"><input type="checkbox" class="nes-checkbox" checked><span>记住我</span></label>
  <div style="display:flex;gap:10px;flex-wrap:wrap;margin:12px 0">
    <button class="nes-btn is-primary">主要按钮</button>
    <button class="nes-btn">次要按钮</button>
    <button class="nes-btn is-disabled">禁用</button>
  </div>
  <div class="nes-container is-rounded" style="margin:12px 0"><h3>卡片标题</h3><p>卡片正文，一句话就够。</p></div>
  <div class="nes-table-responsive">
    <table class="nes-table is-bordered is-centered">
      <thead><tr><th>名称</th><th>数量</th><th>状态</th></tr></thead>
      <tbody><tr><td>松木</td><td>12</td><td>在库</td></tr><tr><td>白蜡</td><td>3</td><td>缺货</td></tr></tbody>
    </table>
  </div>
</section>
"""


SPECS = {
    # ---- classless：什么都不用改
    'water-css':    {'css': ['dist/water.css', 'dist/light.css', '*.css']},
    'new-css':      {'css': ['new.css', '*.css']},
    'simple-css':   {'css': ['simple.css', '*.css']},
    'marx':         {'css': ['css/marx.css', '*.css']},
    'latex-css':    {'css': ['style.css', 'dist/latex.css', '*.css']},
    'holiday-css':  {'css': ['dist/holiday.css', 'holiday.css', '*.css']},
    'concrete-css': {'css': ['concrete.css', 'dist/concrete.css', '*.css']},
    'tacit':        {'css': ['tacit.min.css', 'tacit.css', '*.css']},
    'mvp-css':      {'css': ['mvp.css', '*.css']},
    'sakura':       {'css': ['css/sakura.css', '*.css']},
    'terminal-css': {'css': ['terminal.css', '*.css']},
    'pico':         {'css': ['css/pico.css', 'css/pico.min.css', 'css/*.css']},
    'bamboo':       {'css': ['dist/bamboo.css', 'dist/bamboo.min.css', '*.css']},

    # ---- 有自己语法的库
    'chota':     {'html': CHOTA,     'css': ['dist/chota.css', '*.css']},
    'milligram': {'html': MILLIGRAM, 'css': ['dist/milligram.css', '*.css']},
    'skeleton':  {'html': SKELETON,  'css': ['css/normalize.css', 'css/skeleton.css', '*.css']},
    'spectre':   {'html': SPECTRE,   'css': ['dist/spectre.css', '*.css']},
    'bulma':     {'html': BULMA,     'css': ['css/bulma.css', 'css/bulma.min.css', '*.css']},
    'pure':      {'html': PURE,      'css': ['build/pure.css', 'pure.css', '*.css']},
    'uikit':     {'html': UIKIT,     'css': ['dist/css/uikit.css', 'dist/css/uikit.min.css', '*.css']},
    'tachyons':  {'html': TACHYONS,  'css': ['css/tachyons.css', 'tachyons.css', '*.css']},
    'primer-css': {'html': PRIMER,   'css': ['dist/primer.css', '*.css']},

    # ---- 拟物复古：三套 Windows 拟物共用一套结构
    '98-css': {'html': WIN98, 'css': ['dist/98.css', '98.css', 'style.css', '*.css']},
    'xp-css': {'html': WIN98, 'scss': 'themes/XP/index.scss',
               'css': ['dist/XP.css', 'dist/xp.css', '*.css']},
    '7css':   {'html': WIN98, 'scss': 'gui/index.scss', 'css': ['dist/7.css', '7.css', '*.css']},
    'nes-css': {'html': NES,  'css': ['css/nes.css', 'dist/nes.css', '*.css']},

    # ---- 效果库：类名直接从 CSS 里抽，摆成网格
    'hover-css': {
        'preview': 'effects', 'css': ['css/hover-min.css', 'css/hover.css', '*.css'],
        'selector_re': r'\.(hvr-[a-z0-9-]+)', 'tag': 'a', 'inner': '悬停我', 'cap': 16,
    },
    'magic-css': {
        'preview': 'effects', 'css': ['dist/magic.css', 'magic.css', '*.css'],
        'selector_re': r'\.([a-zA-Z][a-zA-Z0-9]*(?:In|Out))', 'tag': 'div',
        'inner': '动画', 'base_class': 'magictime', 'cap': 15,
    },
    'css-buttons': {
        'preview': 'effects', 'css': ['*.min.css', '*.css'],
        'selector_re': r'\.((?:btn|button)[a-zA-Z0-9_-]*)', 'tag': 'button',
        'inner': '按钮', 'cap': 18,
    },

    # ---- 纯变量库：把它真实定义出来的 token 摆出来
    'open-props':  {'preview': 'tokens', 'css': ['open-props.min.css', 'src/props.*.css']},

    # ---- 仓库自带 demo 直接嵌：结构复杂到手写必错（spinkit 12 种 spinner 各有嵌套）
    'spinkit':     {'preview': 'repo-demo', 'page': 'examples.html'},
    'loaders-css': {'preview': 'repo-demo', 'page': 'demo/demo.html'},
    'hamburgers':  {'preview': 'repo-demo', 'page': 'dist/example.html'},

    # ---- 一个变体一个 iframe：这些库每份 css 都重定义同名 class，塞一页会互相覆盖
    'three-dots': {
        'preview': 'grid', 'css': ['dist/three-dots.css'],
        'classes_re': r'\.(dot-[a-z]+)', 'part_html': '<div class="%s"></div>', 'max_parts': 10,
    },
    'css-loaders': {
        'preview': 'grid', 'part_css': ['css/load*.css'],
        'part_html': '<div class="loader"></div>', 'max_parts': 8,
    },
    'loadingio': {
        'preview': 'grid', 'pages': ['dist/entries/*/index.html'], 'max_parts': 12,
    },

    # ---- 需要 JS 初始化的，手写页面
    'nprogress': {'preview': 'custom'},
    'uiverse-galaxy': {
        # 3804 个社区组件，每个文件自带 <style>，直接当独立页面嵌最忠实
        'preview': 'grid', 'pages': ['Buttons/*.html'], 'max_parts': 12,
    },
}
