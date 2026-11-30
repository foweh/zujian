#!/usr/bin/env node
/**
 * 检查配色参数是否真的生效：同一个字体，两个配色页面，body 背景色必须不同。
 * 为什么单独测：页面用 JS 读 ?bg= 写 CSS 变量，参数没生效时会静默退回白底——
 * 那样"深色配色被否"其实是"深色根本没出现"，投票数据就废了。
 *
 * 用法：node tools/check-palette.js --round f2
 */
'use strict';
const path = require('path');
const fs = require('fs');
const puppeteer = require('/home/foweh/.cache/zj-pptr/node_modules/puppeteer-core');

const ROOT = path.dirname(path.dirname(__filename));
const BASE = 'http://127.0.0.1:8789';
const CHROME = '/usr/bin/google-chrome-stable';

function arg(n, d) { const i = process.argv.indexOf('--' + n); return i >= 0 ? process.argv[i + 1] : d; }

(async () => {
  const round = arg('round', 'f2');
  const man = JSON.parse(fs.readFileSync(path.join(ROOT, 'demos', 'manifest-r' + round + '.json'), 'utf8'));
  const byFont = {};
  for (const it of man.files) {
    const origin = (it.url.match(/fonts\/([^.?]+)\.html/) || [])[1] || it.id;
    (byFont[origin] = byFont[origin] || []).push(it);
  }
  const browser = await puppeteer.launch({
    executablePath: CHROME, headless: 'new',
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const problems = [];
  let checked = 0;
  for (const font of Object.keys(byFont).slice(0, 3)) {
    const colors = [];
    for (const it of byFont[font]) {
      const page = await browser.newPage();
      await page.goto(BASE + it.url, { waitUntil: 'networkidle2', timeout: 20000 });
      await new Promise((r) => setTimeout(r, 250));
      const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
      colors.push([it.id, bg]);
      await page.close();
      checked++;
    }
    const uniq = new Set(colors.map((c) => c[1]));
    if (uniq.size === 1) {
      problems.push(font + '：' + colors.length + ' 个配色的背景色全是 ' + colors[0][1]);
    } else {
      console.log('  ✓ ' + font + '：' + colors.map((c) => c[0] + '=' + c[1]).join('  '));
    }
  }
  await browser.close();
  console.log('检查 ' + checked + ' 个页面，问题 ' + problems.length + ' 个');
  problems.forEach((p) => console.log('  ✗ ' + p));
  process.exit(problems.length ? 1 : 0);
})();
