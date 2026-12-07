// Browser check of the data table's header, which stays in view while the window is scrolled into the
// table, on either frontend: the web2py page keeps it with a fixed clone (views/default/table.load), the
// Next.js page the same way (components/table/useFixedHeader.ts). A scripted request cannot see this; the
// smoke test does not try. Written 2026-12-06, when the Next.js table got the feature.
//
//   npm install playwright-core            (anywhere; then run from that folder, or set NODE_PATH)
//   node scripts/table_header_check.js web2py http://localhost screenshots/some-folder
//   node scripts/table_header_check.js next http://localhost:8881 screenshots/some-folder
//
// Needs a Chromium at /usr/bin/chromium (apt's chromium). Exit code 1 if a check fails.
const { chromium } = require('playwright-core');
const [frontend, base, shots] = process.argv.slice(2);
const pages = { web2py: '/hypatia/default/launch', next: '/scatter' };
// how each frontend switches the References columns on, which makes the table wider than any window
const showReferences = {
  web2py: async (page) => { await page.click('#pt-ref'); await page.click('#tablesettings input[type=submit]'); },
  next: async (page) => { await page.getByRole('button', { name: 'Reference', exact: true }).click(); },
};
if (!pages[frontend] || !base) {
  console.error('usage: node scripts/table_header_check.js web2py|next <base_url> [screenshot folder]');
  process.exit(2);
}
let failed = false;
function ok(name, pass, detail = '') {
  if (!pass) failed = true;
  console.log((pass ? 'ok   ' : 'FAIL ') + name + (detail ? '  ' + detail : ''));
}
// every header cell of the given text that is drawn (the web2py clone is in the page, hidden, from the
// start), with where it is on the screen
const cells = (text) => [...document.querySelectorAll('th')]
  .filter((th) => th.textContent.trim() === text)
  .map((th) => { const r = th.getBoundingClientRect(); return { top: Math.round(r.top), left: Math.round(r.left), width: Math.round(r.width) }; })
  .filter((c) => c.width > 0);
// the one shown at the top of the window, if any: the fixed copy while the table is scrolled into
const atTop = (list) => list.filter((c) => c.width > 0 && c.top >= -1 && c.top < 80);

(async () => {
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', args: ['--no-sandbox', '--disable-gpu'] });
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(base + pages[frontend], { waitUntil: 'networkidle' });
  await page.waitForSelector('table thead th', { timeout: 60000 });
  const tableBox = () => page.evaluate(() => {
    const t = document.querySelector('thead th').closest('table');
    const r = t.getBoundingClientRect();
    return { top: r.top + window.scrollY, height: r.height };
  });
  const scrollTo = async (y) => { await page.evaluate((y) => window.scrollTo(0, y), y); await page.waitForTimeout(400); };

  // above the table: no copy of the header on the screen
  let box = await tableBox();
  await scrollTo(box.top - 300);
  ok(`${frontend}: one header above the table`, (await page.evaluate(cells, 'Fe')).length === 1);

  // 800 px into the table: a copy of the header at the top of the window, over the table's columns
  await scrollTo(box.top + 800);
  let fe = await page.evaluate(cells, 'Fe');
  let top = atTop(fe);
  ok(`${frontend}: header copy at the top while scrolled into the table`, top.length === 1, JSON.stringify(fe));
  const real = fe.find((c) => c.top < -100);
  ok(`${frontend}: the copy's column sits over the table's`, real && top[0] && Math.abs(real.left - top[0].left) <= 1 && Math.abs(real.width - top[0].width) <= 1, JSON.stringify(fe));
  if (shots) await page.screenshot({ path: `${shots}/${frontend}-header-scrolled.png` });

  // a narrow window: the table scrolls sideways in its box, and the copy follows the box's scroll. The
  // web2py page stops shrinking at about 1300 px and the window scrolls instead, so its default table still
  // fits its box in a narrow window; then the References go on, and the table is wider than any window
  await page.setViewportSize({ width: 700, height: 900 });
  await page.waitForTimeout(400);
  const overflows = () => page.evaluate(() => {
    const b = document.querySelector('thead th').closest('table').parentElement;
    return b.scrollWidth > b.clientWidth;
  });
  if (!(await overflows())) {
    await showReferences[frontend](page);
    await page.waitForFunction(() => [...document.querySelectorAll('thead th')].some((th) => /reference/i.test(th.textContent)), null, { timeout: 60000 });
    await page.waitForTimeout(500);
  }
  box = await tableBox();
  await scrollTo(box.top + 800);
  const scrolled = await page.evaluate(() => {
    const t = document.querySelector('thead th').closest('table');
    const b = t.parentElement;
    if (b.scrollWidth <= b.clientWidth) return null;
    b.scrollLeft = 150;   // as far as the box allows, when the table overflows it by less
    return b.scrollLeft;
  });
  await page.waitForTimeout(400);
  ok(`${frontend}: the table's box scrolls sideways in a narrow window`, scrolled > 0, String(scrolled));
  fe = await page.evaluate(cells, 'Fe');
  top = atTop(fe);
  const realNarrow = fe.find((c) => c.top < -100);
  ok(`${frontend}: the copy follows the box's sideways scroll`, realNarrow && top[0] && Math.abs(realNarrow.left - top[0].left) <= 1, JSON.stringify(fe));
  if (shots) await page.screenshot({ path: `${shots}/${frontend}-header-sideways.png` });
  await page.setViewportSize({ width: 1400, height: 900 });

  // as far down as the page goes: the copy is there while the table's end is still below it on the screen,
  // and gone once the end has come up under it (the page usually ends too soon after the table for the
  // window to get there, so the rule is checked either way)
  await scrollTo(10000000);
  const end = await page.evaluate(() => {
    const t = document.querySelector('thead th').closest('table');
    return { bottom: t.getBoundingClientRect().bottom, header: t.tHead.getBoundingClientRect().height };
  });
  const expected = end.bottom > end.header ? 1 : 0;
  ok(`${frontend}: at the page's end the header copy is ${expected ? 'there' : 'gone'}, as the table's end says`,
    atTop(await page.evaluate(cells, 'Fe')).length === expected, JSON.stringify(end));

  // the Next.js page's download buttons: an answer that fails is said on the page and not saved as the file
  // (the error body went into hypatia-<date>.csv until 2026-12-07; the web2py page's downloads are plain links)
  if (frontend === 'next') {
    await scrollTo(0);
    await page.route('**/data/table', async (route) => {
      const body = route.request().postDataJSON();
      if (body && body.download === 'true') await route.fulfill({ status: 500, contentType: 'text/plain', body: 'API down' });
      else await route.fallback();
    });
    let saved = null;
    page.on('download', (d) => { saved = d.suggestedFilename(); });
    await page.getByRole('button', { name: 'csv', exact: true }).click();
    await page.waitForTimeout(1500);
    const said = await page.getByText('The table could not be downloaded').count();
    ok(`${frontend}: a failed download is said on the page and not saved`, said === 1 && saved === null, JSON.stringify({ said, saved }));
    if (shots) await page.screenshot({ path: `${shots}/${frontend}-download-failed.png` });
    await page.unroute('**/data/table');
  }

  await browser.close();
  process.exit(failed ? 1 : 0);
})();
