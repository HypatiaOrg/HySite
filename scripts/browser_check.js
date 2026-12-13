// Browser checks of the web2py frontend: what a scripted request cannot see (the menus, the Enter key, the
// table's toggles, the phone menu, JavaScript errors). Companion to smoke_test.py; written 2026-12-05 for the
// jQuery/Bootstrap upgrade and the page-load error fix of that day.
//
//   npm install playwright-core            (anywhere; then run from that folder, or set NODE_PATH)
//   node scripts/browser_check.js http://localhost:8081 screenshots/some-folder
//
// Needs a Chromium at /usr/bin/chromium (apt's chromium). Takes screenshots of each step into the folder given.
// Exit code 1 if a check fails. The checks change the session's settings and put them back.
const { chromium } = require('playwright-core');
const base = process.argv[2], shots = process.argv[3];
const results = [];
function ok(name, pass, detail = '') { results.push({ name, pass, detail }); console.log((pass ? 'ok   ' : 'FAIL ') + name + (detail ? '  ' + detail : '')); }
(async () => {
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', args: ['--no-sandbox', '--disable-gpu'] });
  const context = await browser.newContext({ viewport: { width: 1400, height: 1100 }, acceptDownloads: true });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  const settled = () => page.waitForLoadState('networkidle');

  for (const name of ['launch', 'density', 'targets', 'hist']) {
    await page.goto(`${base}/hypatia/default/${name}`); await settled();
    ok(`${name}: plot drawn`, await page.locator('.plotly-graph-div').count() > 0);
    // the Bootstrap dropdown of the x axis opens
    await page.click('#xaxis1-dropdown');
    const menu = page.locator('#xaxis1-dropdown + ul.dropdown-menu');
    ok(`${name}: x axis menu opens`, await menu.isVisible());
    await page.screenshot({ path: `${shots}/${name}-xaxis-menu.png` });
    // choosing a stellar property reloads the plot through web2py's ajax
    await page.click('#xaxis1-teff');
    // the plot reloads through ajax after the click; wait for its axis title to say so
    await page.waitForFunction(() => /Temperature/.test(document.querySelector('.plotly-graph-div .xtitle, .plotly-graph-div .x2title')?.textContent || ''), null, { timeout: 15000 }).catch(() => {});
    const xval = await page.inputValue('#xaxis1');
    const title = await page.locator('.plotly-graph-div .xtitle, .plotly-graph-div .x2title').first().textContent().catch(() => '');
    ok(`${name}: x axis set to teff`, xval === 'teff' && /Temperature/.test(title), `hidden input ${xval}, axis title "${title}"`);
    // the Enter key in a filter box applies the value in place (issue #35)
    await page.click('#filter1_1-dropdown'); await page.click('#filter1_1-teff'); await settled();
    await page.fill('input[name=filter1_3]', '5000'); await page.press('input[name=filter1_3]', 'Enter'); await settled();
    const kept = await page.inputValue('input[name=filter1_3]');
    const body = await page.textContent('body');
    ok(`${name}: Enter in the filter keeps the value, no reload error`, kept === '5000' && !/please reload/i.test(body) && (await page.locator('.plotly-graph-div').count()) > 0, `value "${kept}"`);
    await page.screenshot({ path: `${shots}/${name}-after-filter.png` });
    // back to the default so the session does not carry the filter to the next page
    await page.click('#filter1_1-dropdown'); await page.click('#filter1_1-none'); await settled();
    await page.click('#xaxis1-dropdown'); await page.click('#xaxis1-Fe').catch(async () => { await page.click('text=/^Fe$/'); }); await settled();
  }

  // the camera button saves the plot under the plot's title (Plotly names the file after it): the Density Map
  // had no title and saved "newplot.png" (issue #56)
  for (const name of ['launch', 'density']) {
    await page.goto(`${base}/hypatia/default/${name}`); await settled();
    await page.hover('.plotly-graph-div');
    const download = page.waitForEvent('download', { timeout: 15000 }).catch(() => null);
    await page.click('.modebar-btn[data-title^="Download"]', { timeout: 5000 }).catch(() => {});
    const file = await download;
    const filename = file ? file.suggestedFilename() : '(no download)';
    ok(`${name}: saved image named after the title`, /^\d+-stars-selected\.png$/.test(filename), filename);
  }

  // the table under the Scatter plot: the References toggle, the hover popover, the catalogs select2
  await page.goto(`${base}/hypatia/default/launch`); await settled();
  await page.waitForSelector('#stars table', { timeout: 20000 }).catch(() => {});
  ok('table present', await page.locator('#stars table').count() > 0);
  const rowsBefore = await page.locator('#stars table tbody tr').count();
  // the References toggle reloads the table (table_options.html refresh_table) with the hover text on the cells
  await page.click('#pt-ref');
  await page.waitForFunction(() => document.querySelectorAll('#stars b[title]').length > 0, null, { timeout: 20000 }).catch(() => {});
  const cells = page.locator('#stars b[title]');
  ok('references: cells carry their hover text', await cells.count() > 0, `${await cells.count()} cells, ${rowsBefore} rows`);
  await page.screenshot({ path: `${shots}/table-references.png` });
  await page.click('#pt-ref'); await page.waitForTimeout(2000);
  const s2 = page.locator('.select2-container').first();
  ok('select2: catalogs box rendered', await s2.count() > 0);
  if (await s2.count() > 0) {
    await s2.scrollIntoViewIfNeeded(); await s2.locator('.select2-selection').click(); await page.waitForTimeout(500);
    const options = await page.locator('.select2-results__option').count();
    ok('select2: catalogs list opens', options > 0, `${options} options`);
    await page.screenshot({ path: `${shots}/table-catalogs-select2.png` });
    await page.keyboard.press('Escape');
  }

  // the navbar collapses to a button on a phone and opens on a click
  await page.setViewportSize({ width: 500, height: 900 });
  await page.goto(`${base}/hypatia/default/launch`); await settled();
  const toggle = page.locator('.navbar-toggle');
  ok('phone: navbar toggle shown', await toggle.isVisible());
  if (await toggle.isVisible()) {
    await toggle.click(); await page.waitForTimeout(800);
    ok('phone: menu opens', await page.locator('.navbar-collapse.in').count() > 0);
    await page.screenshot({ path: `${shots}/phone-menu.png` });
  }

  ok('no JavaScript errors', errors.length === 0, errors.slice(0, 5).join(' | '));
  await browser.close();
  const failed = results.filter(r => !r.pass).length;
  console.log(`${results.length - failed} of ${results.length} browser checks passed`);
  process.exit(failed ? 1 : 0);
})().catch(e => { console.error('script error', e); process.exit(2); });
