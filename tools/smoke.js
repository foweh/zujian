#!/usr/bin/env node
/**
 * 投票台冒烟测试：页面能打开、清单读到了、iframe 里真有东西、投票按钮真能写进日志。
 *
 * 为什么单独测这个：demo 全部正常但投票台不工作，等于整件事白做。
 *
 * 用法：node tools/smoke.js --round 1
 */
'use strict';
const path = require('path');
const fs = require('fs');
const puppeteer = require('/home/foweh/.cache/zj-pptr/node_modules/puppeteer-core');

const ROOT = path.dirname(path.dirname(__filename));
const BASE = 'http://127.0.0.1:8789';
const CHROME = '/usr/bin/google-chrome-stable';

function arg(n, d) {
  const i = process.argv.indexOf('--' + n);
  return i >= 0 ? process.argv[i + 1] : d;
}

(async () => {
  const round = arg('round', '1');
  const cat = arg('cat', '');
  const logPath = path.join(ROOT, 'out', 'votes-r' + round + '.jsonl');
  const before = fs.existsSync(logPath)
    ? fs.readFileSync(logPath, 'utf8').split('\n').filter(Boolean).length : 0;

  const browser = await puppeteer.launch({
    executablePath: CHROME, headless: 'new',
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1200, height: 860 });
  const errs = [];
  page.on('pageerror', (e) => errs.push(String(e).slice(0, 200)));

  await page.goto(BASE + '/preview/vote.html?round=' + round + (cat ? '&cat=' + cat : ''),
    { waitUntil: 'networkidle2' });
  await new Promise((r) => setTimeout(r, 1200));

  const info = await page.evaluate(() => {
    const f = document.getElementById('frame');
    const d = f && f.contentDocument;
    return {
      counter: document.getElementById('counter').textContent,
      stage: document.getElementById('stage').textContent,
      code: document.getElementById('code').textContent,
      src: f ? f.getAttribute('src') : null,
      frameHeight: d ? d.body.scrollHeight : -1,
      warn: document.getElementById('warn').textContent.trim(),
    };
  });

  // 写入链路单独用 round=smoke 验，绝不往真的投票日志里塞假数据
  const smokeLog = path.join(ROOT, 'out', 'votes-rsmoke.jsonl');
  fs.writeFileSync(smokeLog, '');
  const wrote = await page.evaluate(async () => {
    const r = await fetch('/api/vote', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: '__smoke__', vote: 'like', round: 'smoke' }),
    });
    return r.status;
  });
  const smokeLines = fs.readFileSync(smokeLog, 'utf8').trim().split('\n').filter(Boolean).length;
  fs.unlinkSync(smokeLog);

  await page.screenshot({ path: path.join(ROOT, 'out', 'smoke-vote.png') });
  await browser.close();

  const problems = [];
  if (errs.length) problems.push('页面报错：' + errs.join(' | '));
  if (!/\d+ \/ [1-9]\d*/.test(info.counter)) problems.push('清单没读进来（counter=' + info.counter + '）');
  if (!info.src) problems.push('iframe 没设 src');
  if (info.frameHeight < 100) problems.push('iframe 里没内容');
  if (info.warn) problems.push('页面警告：' + info.warn);
  if (wrote !== 200 || smokeLines !== 1) problems.push('POST /api/vote 没写进日志（status=' + wrote + '）');

  console.log('清单：' + info.counter + ' · 当前 ' + info.code + ' · ' + info.stage);
  console.log('日志：' + before + ' 行（本轮已有投票，未被测试污染）');
  console.log('截图：out/smoke-vote.png');
  if (problems.length) {
    console.log('\n问题：');
    problems.forEach((p) => console.log('  ✗ ' + p));
    process.exit(1);
  }
  console.log('✓ 投票台正常');
})();
