// Optional end-to-end checks on the actual single-file release. No server or model.
const assert = require('node:assert/strict');
const { resolve } = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

const folder = process.argv[2] || 'build/v0.5';
const errors = [];

async function check(browser, filename, route, run) {
  const url = pathToFileURL(resolve(folder, filename)).href;
  const page = await browser.newPage({ offline: true, viewport: { width: 1250, height: 880 } });
  page.on('pageerror', (err) => errors.push(err.message));
  page.on('request', (req) => {
    if (/^https?:/.test(req.url())) errors.push('Unexpected network request');
  });
  try {
    await page.goto(url + route, { waitUntil: 'domcontentloaded', timeout: 90000 });
    await run(page, url);
    await page.setViewportSize({ width: 360, height: 780 });
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    assert.deepEqual(errors, []);
    console.log(filename, 'OK');
  } finally {
    await page.close();
  }
}

async function videos(page, selector, n) {
  await page.waitForFunction(([sel, count]) => {
    const clips = Array.from(document.querySelectorAll(sel));
    return clips.length === count && clips.every((v) => v.readyState >= 2);
  }, [selector, n]);
}

async function closeDialog(page) {
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => !document.querySelector('#dialog').open);
  // The native close event runs after the dialog is hidden.
  await page.waitForFunction(() => !document.querySelector('#dialog .dialog-body'));
  assert.equal(await page.locator('#dialog > #modal').count(), 1, 'Dialog must remain reusable');
  assert.equal(await page.locator('#dialog video').count(), 0);
}

async function main() {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    for (const file of ['three-ways.html', 'lip-and-tsl.html']) {
      await check(browser, file, '#/tasks', async (page) => {
        for (let i = 0; i < 2; i++) {
          await page.locator('[data-action="watch"]').first().click();
          await videos(page, '#dialog video', 2);
          await closeDialog(page);
        }
      });
    }
    await check(browser, 'core.html', '', async (page) => {
      await page.locator('#probe-clip').waitFor();
      assert.equal(await page.locator('.probe-tabs a').count(), 4);
      await page.locator('#probe-clip').selectOption({ index: 2 });
      await page.waitForFunction(() => document.querySelector('#probe-trial img')?.naturalWidth);
      assert.equal(await page.locator('[data-probe]').count(), 3);
    });
    await check(browser, 'transfer.html', '', async (page) => {
      await videos(page, '.xfer video', 6);
      await page.locator('[data-xfer=group]').selectOption('conditions');
      await page.locator('[data-xfer=method]').selectOption('mixed');
      await videos(page, '.xfer video', 6);
      assert.deepEqual(await page.locator('.xfer-metrics b').allTextContents(),
        ['24 / 80', '32 / 32', '27 / 80', '80 / 800', '6 / 400']);
      assert.match(await page.locator('.xfer-table').first().textContent(), /36 \/ 800/);
    });
    await check(browser, 'Motion2Meaning.html', '#/tasks', async (page, url) => {
      await page.locator('[data-action="watch"]').first().click();
      await videos(page, '#dialog video', 2);
      await closeDialog(page);
      await page.goto(url + '#/board?suite=c0a3f7ed5d81&track=agent&left=qwen3vl-trace-test&right=qwen3vl-examples-test');
      await page.locator('#dialog .compare-note').waitFor();
      assert.match(await page.locator('#dialog .compare-note').innerText(), /p = 0\.218750/);
      const open = page.locator('#dialog [data-action=read-comparison]');
      assert.equal(await open.count(), 36);
      await page.locator('#dialog [data-action=compare-filter][data-value=right]').click();
      assert.equal(await open.count(), 10);
      await open.first().click();
      await page.locator('#dialog [data-action=compare-back]').click();
      await closeDialog(page);
      await page.goto(url + '#/data');
      await page.locator('.dataset-grid').waitFor();
      assert.equal(await page.locator('.dataset-panel').count(), 11);
      // The two supplemental pages should also remain navigable inside the combined archive.
      await page.goto(url + '#/data/newwords?phase=holdout&mode=lip&word=撸&method=balanced');
      await videos(page, '.study video', 2);
      assert.match(await page.locator('.lab-shared').innerText(), /4.344 \/ 80/);
      assert.equal(await page.locator('select[data-choice=method]').inputValue(), 'balanced');
      await page.locator('.study .actions a').click();
      await page.locator('.overview a[href="#/data/matched"]').click();
      await page.waitForFunction(() => {
        const images = [...document.querySelectorAll('.match-sample')];
        return images.length === 2 && images.every((img) => img.naturalWidth > 0);
      });
      await page.goBack();
      await page.locator('.overview').waitFor();
    });
  } finally {
    await browser.close();
  }
}
main().catch((error) => {
  console.error(error, errors);
  process.exitCode = 1;
});
