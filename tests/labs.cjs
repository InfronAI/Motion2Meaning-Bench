// End-to-end checks on the supplementary pages. Uses local Chrome, with network disabled.
const assert = require('node:assert/strict');
const { resolve } = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

const folder = process.argv[2] || 'build/v0.5';
const live = /^http:\/\/127\.0\.0\.1:\d+$/.test(folder);
const which = process.argv[3];
const screens = process.env.M2M_SCREENS;
async function shot(page, label) {
  if (screens) await page.screenshot({ path: resolve(screens, label + '.png') });
}
async function checkSize(page) {
  const overflow = await page.evaluate(() => {
    const main = document.querySelector('main');
    return [document.documentElement.scrollWidth - innerWidth, main.scrollWidth - main.clientWidth];
  });
  assert.ok(overflow.every((n) => n < 2), 'Unexpected horizontal overflow ' + overflow);
}
async function videos(page) {
  await page.waitForFunction(() => {
    const clips = Array.from(document.querySelectorAll('.study video'));
    return clips.length === 2 && clips.every((v) => v.readyState >= 2 && !v.seeking) &&
      !document.querySelector('#sync-range').disabled;
  });
}
async function words(page, change) {
  await videos(page);
  assert.equal(await page.locator('[data-choice="word"]').count(), 10);
  assert.equal(await page.locator('.lab-scores td').count(), 20);
  await page.locator('.lab-timing summary').click();
  assert.equal(await page.locator('.lab-timing details tbody tr').count(), 4);
  assert.match(await page.locator('.lab-timing h2').innerText(), /16 frames/);
  await page.locator('.lab-overlap summary').click();
  assert.match(await page.locator('.lab-overlap').innerText(), /142.05 \/ 118.105/);
  assert.ok((await page.locator('.xfer-metrics').innerText()).includes('9 / 50'));
  await shot(page, 'newwords');
  await change('method', 'balanced');
  assert.equal(await page.locator('select[data-choice="fold"] option').count(), 6);
  await change('actor', 'Mpc');
  await change('fold', '5');
  await page.locator('[data-choice="word"][value="我"]').click();
  await videos(page);
  assert.match(decodeURIComponent(page.url()), /actor=Mpc.*word=我.*fold=5/);
  await page.locator('.lab-scores summary').click();
  assert.ok(!(await page.locator('.lab-scores p').nth(1).innerText()).includes('Mpc'));
  await change('study', 'drop_word');
  await page.locator('.lab-overlap summary').click();
  assert.match(await page.locator('.lab-overlap').innerText(),/177.615 \/ 134.59/);
  assert.equal(await page.locator('[data-choice="word"]').count(), 9);
  assert.equal(await page.locator('[data-choice="word"][value="饿"]').count(), 0);
  assert.equal(await page.locator('select[data-choice="fold"] option').count(), 20);
  await change('actor', 'Fwml');
  await change('mode', 'write');
  assert.equal(await page.locator('.lab-timing').count(), 0);
  await videos(page);
  const trace = page.locator('[data-sync="trace"]');
  await trace.click();
  await page.waitForFunction(() => document.querySelectorAll('.study canvas:not([hidden])').length === 2);
  await change('method', 'count');
  await page.locator('[data-choice="word"][value="耳"]').click();
  await videos(page);
  await page.locator('[data-sync="next"]').click();
  await change('mode', 'sign');
  assert.match(await page.locator('.lab-timing h2').innerText(), /8 frames/);
  await change('method', 'balanced');
  await change('fold', '19');
  await videos(page);
  const deep = page.url();
  await page.reload({ waitUntil: 'domcontentloaded', timeout: 90000 });
  await videos(page);
  assert.equal(page.url(), deep);
  await page.setViewportSize({ width: 360, height: 800 });
  await shot(page, 'newwords-mobile');
  await checkSize(page);
  await page.locator('.study .actions a').click();
  await page.locator('.overview a[href="#/data/newwords"]').click();
  await videos(page);
  await page.setViewportSize({width:1240,height:900});
  await change('phase','holdout');
  await change('study','primary');
  await change('mode','lip');
  await change('actor','Fdx');
  await change('method','balanced');
  await change('omitted','Mpc');
  await change('fold','4');
  await page.locator('[data-choice="word"][value="撸"]').click();
  await videos(page);
  assert.match(await page.locator('.xfer-metrics').innerText(), /2.7 \/ 20/);
  assert.equal(await page.locator('[data-choice="word"]').count(),5);
  assert.equal(await page.locator('.lab-scores td').count(),20);
  assert.match(await page.locator('.lab-shared').innerText(), /4.344 \/ 80/);
  assert.match(await page.locator('.lab-shared').innerText(), /1.646 \/ 64/);
  await page.locator('.lab-held summary').click();
  await page.locator('.lab-shared').scrollIntoViewIfNeeded();
  await shot(page, 'holdout');
  await page.setViewportSize({width:320,height:800});
  await checkSize(page);
  await change('mode','sign');
  await change('actor','04');
  await change('scope','all');
  await change('study','drop_word');
  await change('fold','19');
  await videos(page);
  assert.equal(await page.locator('[data-choice="word"]').count(),8);
  assert.equal(await page.locator('.lab-scores td').count(),18);
  assert.equal(await page.locator('.lab-shared').count(),0);
  assert.equal(await page.locator('[data-choice="mode"] option').count(),2);
  await change('scope','shared');
  await videos(page);
  assert.equal(await page.locator('[data-choice="word"]').count(),4);
  assert.match(await page.locator('.lab-shared').innerText(), /5.333 \/ 64/);
  await checkSize(page);
}

async function matched(page, change) {
  const loaded = () => page.waitForFunction(() => {
    const images = [...document.querySelectorAll('.match-sample')];
    return images.length === 2 && images.every((img) => img.complete && img.naturalWidth && img.clientHeight > 20);
  });
  await loaded();
  await shot(page, 'matched');
  const selected = page.locator('select[data-choice=split]');
  if (await selected.inputValue() === 'test') {
    assert.equal(await page.locator('button[data-choice=pair]').count(), 6);
    await change('family', 'digits');
    await page.locator('button[value=n13]').click();
    assert.match(await page.locator('.matched .xfer-table').first().innerText(), /Common prefix ”qbsb”/);
  }
  await change('split', 'dev');
  await change('family', 'digits');
  await change('model', 'gemma');
  assert.equal(await page.locator('button[data-choice=pair]').count(), 4);
  await page.locator('button[value=n04]').click();
  await loaded();
  const proof = page.locator('.matched .xfer-table').first();
  assert.match(await proof.innerText(), /Mandate correct common prefix ”May Day”/);
  await page.locator('.lab-scores summary').click();
  assert.match(await page.locator('.lab-scores').innerText(), /Additional prefix ”May Day”/);
  await change('input','shuffled');
  await loaded();
  await page.locator('.match-scrub input').press('Home');
  const from = await page.locator('.match-source output').first().textContent();
  assert.equal(await page.locator('.match-scrub output').innerText(),'1 / 16');
  await page.locator('.match-scrub button').click();
  await page.waitForFunction(()=>document.querySelector('.match-scrub output').innerText==='16 / 16');
  assert.notEqual(await page.locator('.match-source output').first().textContent(), from);
  await change('input','white-video');
  assert.equal(await page.locator('.match-white').count(),2);
  assert.equal(await page.locator('.match-scrub').count(),0);
  await change('mode','write');
  await change('input','board');
  await page.waitForFunction(()=> {
    const art=[...document.querySelectorAll('.match-board')];
    return art.length===2 && art.every((img)=>img.naturalWidth>0 && img.clientWidth>0);
  });
  await shot(page,'matched-board');
  const extra=page.locator('.lab-canvas');
  assert.equal(await extra.locator(':scope > .table-scroll tbody tr').count(),4);
  await extra.locator('.lab-shift-table summary').click();
  assert.equal(await extra.locator('details tbody tr').count(),5);
  assert.doesNotMatch(await extra.innerText(),/undefined|NaN/);
  await page.waitForFunction(() => {
    const pics=[...document.querySelectorAll('.match-canvases img')];
    return pics.length===2 && pics.every((img)=>img.naturalWidth>0 && img.clientWidth>1);
  });
  assert.equal(await extra.locator('.match-canvases figure').count(),4);
  await extra.scrollIntoViewIfNeeded();
  await shot(page,'matched-canvas');
  await page.setViewportSize({width:320,height:800});
  await checkSize(page);
  await page.setViewportSize({width:1180,height:820});
  await change('input','white-image');
  assert.equal(await page.locator('.match-white').count(),2);
  await change('mode','sign');
  assert.equal(await extra.count(),0);
  await change('input','ordered');
  await change('model','qwen');
  await loaded();
  await page.setViewportSize({width:360,height:820});
  await checkSize(page);
  await shot(page,'matched-mobile');
  await page.locator('.study .actions a').click();
  await page.locator('.overview a[href="#/data/matched"]').click();
  await loaded();
}

async function run(browser, name, test) {
  if (which && which !== name) return;
  const page = await browser.newPage({ offline: !live, viewport: { width: 1280, height: 900 } });
  if (live) page.setDefaultTimeout(120000);
  const errors = [];
  page.on('pageerror', (err) => errors.push(err.message));
  page.on('request', (r) => {
    if (/^https?:/.test(r.url()) && !(live && new URL(r.url()).origin === folder))
      errors.push('Unexpected network request');
  });
  try {
    const url = live ? folder + '/#/data/' + name : pathToFileURL(resolve(folder, name + '.html')).href;
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 90000 });
    await page.locator('.study h1, .study [role="alert"]').first().waitFor();
    assert.equal(await page.locator('.study [role="alert"]').count(), 0);
    const change = (key, value) => page.locator('select[data-choice="' + key + '"]').selectOption(value);
    await checkSize(page);
    await test(page, change);
    for (const width of [320, 390, 760, 990, 1180]) {
      await page.setViewportSize({ width, height: 820 });
      await checkSize(page);
    }
    assert.deepEqual(errors, []);
    console.log(name, 'OK');
  } catch (err) {
    console.error(errors, await page.locator('main').innerText().then((v) => v.slice(0, 350)));
    throw err;
  } finally { await page.close(); }
}

async function main() {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    await run(browser, 'newwords', words);
    await run(browser, 'matched', matched);
  } finally { await browser.close(); }
}
main().catch((err) => { console.error(err); process.exitCode = 1; });
