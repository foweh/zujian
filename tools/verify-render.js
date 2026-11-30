#!/usr/bin/env node
/**
 * 真渲染检查：每个 demo 在真 Chrome 里打开，抓三样东西。
 *
 * 1. 控制台报错 —— JS 库初始化失败只会静默变成白框，这里能抓到
 * 2. 元素是否真的画出来了（有尺寸的元素个数）
 * 3. 样式是否真的生效 —— 和「只有同样 markup、不加载库 css」的对照组比指纹，
 *    一模一样说明库的样式根本没起作用（路径错 / 被剪裁 / 选择器不匹配）
 *
 * 用法：
 *   node tools/verify-render.js --round 1
 *   node tools/verify-render.js --round 1 --only bulma,pico
 */
'use strict';
const path = require('path');
const fs = require('fs');
const puppeteer = require('/home/foweh/.cache/zj-pptr/node_modules/puppeteer-core');

const ROOT = path.dirname(path.dirname(__filename));
const BASE = 'http://127.0.0.1:8789';
const CHROME = '/usr/bin/google-chrome-stable';

function arg(name, def) {
  const i = process.argv.indexOf('--' + name);
  return i >= 0 ? process.argv[i + 1] : def;
}

// 在页面里算一个"样式指纹"：几个关键元素的计算样式拼起来
async function fingerprint(page) {
  return page.evaluate(() => {
    const pick = (el, props) => {
      if (!el) return null;
      const cs = getComputedStyle(el);
      return props.map((p) => cs.getPropertyValue(p)).join('|');
    };
    const props = ['font-family', 'font-size', 'background-color', 'color',
      'border-top-width', 'border-radius', 'padding', 'box-shadow', 'line-height'];
    const btn = document.querySelector('button, .btn, .button, a[class]');
    const body = document.body;
    let visible = 0;
    document.querySelectorAll('*').forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.width > 4 && r.height > 4) visible++;
    });
    return {
      body: pick(body, props),
      btn: pick(btn, props),
      visible,
      height: document.body.scrollHeight,
      frames: document.querySelectorAll('iframe').length,
      imgs: document.querySelectorAll('img').length,
      brokenImgs: Array.from(document.querySelectorAll('img')).filter((i) => i.getAttribute('src') && (!i.complete || i.naturalWidth === 0)).length,
    };
  });
}

(async () => {
  const round = arg('round', '1');
  const only = (arg('only', '') || '').split(',').filter(Boolean);
  const manifest = JSON.parse(
    fs.readFileSync(path.join(ROOT, 'demos', 'manifest-r' + round + '.json'), 'utf8'));

  const browser = await puppeteer.launch({
    executablePath: CHROME,
    headless: 'new',
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--font-render-hinting=none'],
  });

  const problems = [];
  const rows = [];

  for (const it of manifest.files) {
    if (only.length && !only.includes(it.id)) continue;
    const page = await browser.newPage();
    await page.setViewport({ width: 900, height: 700 });
    const errs = [];
    page.on('response', (res) => {
      if (res.status() < 400) return;
      const u = res.url();
      if (/favicon\.ico$/.test(u)) return;                 // 浏览器自动请求，不算问题
      if (/\.(woff2?|ttf|otf|eot)(\?|$)/i.test(u)) return;  // 字体被剪裁了，落到系统字体，能看
      if (/\.(png|jpe?g|gif|webp|svg|ico)(\?|$)/i.test(u)) { errs.push('缺图 ' + u.split('/').pop()); return; }
      errs.push('HTTP ' + res.status() + ' ' + u.replace(BASE, ''));
    });
    page.on('console', (m) => {
      if (m.type() !== 'error') return;
      const t = m.text();
      if (/Failed to load resource/i.test(t)) return;   // 已经用 response 事件更精确地记了
      errs.push(t.slice(0, 160));
    });
    page.on('pageerror', (e) => errs.push('pageerror: ' + String(e).slice(0, 160)));
    const url = BASE + (it.url || '/demos/' + it.file);
    let fp = null;
    try {
      await page.goto(url, { waitUntil: 'networkidle2', timeout: 20000 });
      await new Promise((r) => setTimeout(r, 700));
      fp = await fingerprint(page);
    } catch (e) {
      problems.push({ id: it.id, kind: '打不开', detail: String(e).slice(0, 120) });
      await page.close();
      continue;
    }

    // 对照组：同样 markup、不加载库 css（只有我们的版面 css）
    let ctrl = null;
    if (it.preview === 'uniform') {
      const cpath = path.join(ROOT, 'demos', '_ctrl.html');
      const html = fs.readFileSync(path.join(ROOT, 'demos', it.file), 'utf8')
        .replace(/<link rel="stylesheet" href="\.\.\/vendor\/[^"]+">/g, '');
      fs.writeFileSync(cpath, html);
      const p2 = await browser.newPage();
      await p2.setViewport({ width: 900, height: 700 });
      await p2.goto(BASE + '/demos/_ctrl.html', { waitUntil: 'networkidle2', timeout: 20000 });
      await new Promise((r) => setTimeout(r, 300));
      ctrl = await fingerprint(p2);
      await p2.close();
    }

    // 片段类（Tailwind 抽出来的）：同样是"把 css 去掉再渲一遍"的对照。
    // 抽出来的片段全靠 Tailwind 类生效，css 没加载上就是一堆裸文字 —— 不查出来，
    // 投出来的差评记在设计头上，其实是我的锅。
    if (it.preview === 'snippet') {
      const cpath = path.join(ROOT, 'demos', '_ctrl.html');
      const src = fs.readFileSync(path.join(ROOT, it.url.replace(/^\//, '')), 'utf8')
        .replace(/<link[^>]*tailwind[^>]*>/g, '');
      fs.writeFileSync(cpath, src);
      const p2 = await browser.newPage();
      try {
        await p2.setViewport({ width: 900, height: 700 });
        await p2.goto(BASE + '/demos/_ctrl.html', { waitUntil: 'networkidle2', timeout: 20000 });
        await new Promise((r) => setTimeout(r, 250));
        ctrl = await fingerprint(p2);
      } catch (e) {
        // 对照页崩了不该让整轮检查挂掉：记一条问题，继续检查下一个
        problems.push({ id: it.id, kind: '对照组跑不起来', detail: String(e).slice(0, 100) });
      } finally {
        await p2.close().catch(() => {});
      }
    }

    // 字体类：@font-face 路径写错时页面会用系统字体照样渲染，肉眼看不出问题，
    // 但投出来的"这个字体不好看"其实是"字体根本没加载"。所以直接问浏览器它认不认这个字体族。
    if (it.preview === 'font') {
      const loaded = await page.evaluate(async () => {
        try {
          await document.fonts.ready;
          return document.fonts.check('40px zjfont');
        } catch (e) { return false; }
      });
      if (!loaded) problems.push({ id: it.id, kind: '字体没加载', detail: '@font-face 没生效，页面在用系统字体' });
    }

    if (errs.length) problems.push({ id: it.id, kind: '控制台报错', detail: errs.slice(0, 2).join(' / ') });
    // 单个按钮/徽章本来就只有 40~60px 高，不能拿"整页"的阈值去卡它；
    // 判空的正确标准是"既矮又没有可见元素"。
    if (fp.height < 40 && fp.visible < 3) {
      problems.push({ id: it.id, kind: '页面几乎空白', detail: 'scrollHeight=' + fp.height + ' 可见元素=' + fp.visible });
    }
    if (fp.brokenImgs > 0) problems.push({ id: it.id, kind: '图片裂了', detail: fp.brokenImgs + ' 张' });
    if (ctrl && fp.body === ctrl.body && fp.btn === ctrl.btn) {
      problems.push({ id: it.id, kind: '样式没生效', detail: '和"没有库 css"的对照组完全一样' });
    }
    rows.push({ id: it.id, visible: fp.visible, h: fp.height, frames: fp.frames, errs: errs.length });
    await page.close();
  }

  await browser.close();

  console.log('检查 ' + rows.length + ' 个 demo，问题 ' + problems.length + ' 个');
  if (rows.length && rows.every((r) => r.visible < 8)) {
    console.log('⚠ 所有页面可见元素都很少，先确认服务是不是起着');
  }
  const byKind = {};
  for (const p of problems) (byKind[p.kind] = byKind[p.kind] || []).push(p);
  for (const k of Object.keys(byKind)) {
    console.log('\n## ' + k + '（' + byKind[k].length + '）');
    for (const p of byKind[k]) console.log('  ✗ ' + p.id.padEnd(18) + ' ' + p.detail);
  }
  process.exit(problems.length ? 1 : 0);
})();
