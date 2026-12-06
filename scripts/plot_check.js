// Browser check of the plot pages' layout on either frontend, for what a scripted request cannot see: the
// controls under the plot start clear of the x axis label (the histogram page's Bin size box lay over
// "[Fe/H]" on the Next.js page, 2026-12-06); the Density Map carries the "N stars selected" title and the
// "Hypatia Catalog <date>" note on a line of its own under the colour bar's title (issue #56; the note ran
// into the title on 2026-12-06); and, on the Next.js page, a changed axis empties its bin size box (issue
// #56; the web2py page's reset is checked by the smoke test, which can see its session).
//
//   npm install playwright-core            (anywhere; then run from that folder, or set NODE_PATH)
//   node scripts/plot_check.js web2py http://localhost screenshots/some-folder
//   node scripts/plot_check.js next http://localhost:8881 screenshots/some-folder
//
// Needs a Chromium at /usr/bin/chromium (apt's chromium). Exit code 1 if a check fails.
const { chromium } = require('playwright-core');
const [frontend, base, shots] = process.argv.slice(2);
const pages = {
  web2py: { hist: '/hypatia/default/hist', density: '/hypatia/default/density' },
  next: { hist: '/hist', density: '/density' },
};
if (!pages[frontend] || !base) {
  console.error('usage: node scripts/plot_check.js web2py|next <base_url> [screenshot folder]');
  process.exit(2);
}
let failed = false;
function ok(name, pass, detail = '') {
  if (!pass) failed = true;
  console.log((pass ? 'ok   ' : 'FAIL ') + name + (detail ? '  ' + detail : ''));
}
// where an element is on the screen, rounded
const box = (el) => {
  if (!el) return null;
  const r = el.getBoundingClientRect();
  return { left: Math.round(r.left), top: Math.round(r.top), right: Math.round(r.right), bottom: Math.round(r.bottom) };
};
// the plot's text elements by their content: Plotly draws the title, the axis labels, the colour bar's
// title and the note as SVG text
const plotText = (pattern) => [...document.querySelectorAll('.js-plotly-plot text, .plotly-graph-div text')]
  .find((t) => pattern.test(t.textContent));

(async () => {
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', args: ['--no-sandbox', '--disable-gpu'] });
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  const drawn = async () => {
    await page.waitForSelector('.js-plotly-plot .infolayer, .plotly-graph-div .infolayer', { timeout: 60000 });
    await page.waitForTimeout(500);
  };

  // the histogram page: the Bin size box starts under the x axis label
  await page.goto(base + pages[frontend].hist, { waitUntil: 'networkidle' });
  await drawn();
  const hist = await page.evaluate(`(${box})(document.querySelector('.g-xtitle text'))`)
    .then(async (label) => ({ label, input: await page.evaluate(`(${box})(document.querySelector('input[name=hist_bin_size], #hist_bin_size'))`) }));
  ok(`${frontend}: the Bin size box lies under the x axis label`,
    hist.label && hist.input && hist.input.top >= hist.label.bottom, JSON.stringify(hist));
  if (shots) await page.screenshot({ path: `${shots}/${frontend}-hist-controls.png` });

  // the density map: the title, and the note on its own line under the colour bar's title, inside the figure
  await page.goto(base + pages[frontend].density, { waitUntil: 'networkidle' });
  await drawn();
  const density = await page.evaluate(`(() => {
    const box = ${box}; const plotText = ${plotText};
    const plot = document.querySelector('.js-plotly-plot, .plotly-graph-div');
    return { title: box(plotText(/stars selected|planets selected/)), barTitle: box(plotText(/Number of stars per bin/)),
             note: box(plotText(/^Hypatia Catalog \\d{4}-\\d{2}-\\d{2}$/)), plot: box(plot),
             svgHeight: plot.querySelector('svg.main-svg').getBoundingClientRect().height };
  })()`);
  ok(`${frontend}: the Density Map has the "stars selected" title`, Boolean(density.title), JSON.stringify(density.title));
  ok(`${frontend}: the date note sits under the colour bar's title, not beside it`,
    density.note && density.barTitle && density.note.top >= density.barTitle.bottom, JSON.stringify({ note: density.note, barTitle: density.barTitle }));
  ok(`${frontend}: the note is inside the figure, whose box is as tall as it is`,
    density.note && density.note.bottom <= density.plot.bottom && Math.abs(density.svgHeight - (density.plot.bottom - density.plot.top)) <= 1,
    JSON.stringify({ note: density.note, plot: density.plot, svgHeight: density.svgHeight }));
  if (shots) await page.screenshot({ path: `${shots}/${frontend}-density-note.png` });

  // the Next.js histogram page: a typed bin size goes when the axis changes
  if (frontend === 'next') {
    await page.goto(base + pages.next.hist + '?hist_bin_size=0.3', { waitUntil: 'networkidle' });
    await drawn();
    const before = await page.inputValue('input[name=hist_bin_size]');
    ok('next: the page URL fills the Bin size box', before === '0.3', before);
    await page.getByRole('button', { name: /^X-axis parameter:/ }).click();
    await page.locator('.dropdown-panel').getByRole('button', { name: 'Si', exact: true }).click();
    await page.waitForFunction(() => /Si/.test(document.querySelector('.g-xtitle text')?.textContent ?? ''), null, { timeout: 60000 });
    await page.waitForTimeout(500);
    const after = await page.inputValue('input[name=hist_bin_size]');
    ok('next: the box is emptied when the axis changes', after === '', JSON.stringify(after));
    if (shots) await page.screenshot({ path: `${shots}/next-hist-bin-reset.png` });
  }

  await browser.close();
  process.exit(failed ? 1 : 0);
})();
