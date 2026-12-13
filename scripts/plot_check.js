// Browser check of the plot pages' layout on either frontend, for what a scripted request cannot see: the
// controls under the plot start clear of the x axis label (the histogram page's Bin size box lay over
// "[Fe/H]" on the Next.js page, 2026-12-06); the Density Map carries the "N stars selected" title and the
// "Hypatia Catalog <date>" note on a line of its own under the colour bar's title (issue #56; the note ran
// into the title on 2026-12-06); on the Next.js page, a changed axis empties its bin size box (issue
// #56; the web2py page's reset is checked by the smoke test, which can see its session); and the Scatter,
// Target Lists and Density Map plots show one view of the data: the same data area, in pixels and in place,
// with the same ranges (the owner's choice, 2026-12-06); with the histograms along the axes on, the figure keeps
// its size, the data area is smaller with the same shape, the settings form does not move, the two bin size boxes
// are on two lines, and the histogram page's legend lies inside its plot (the project scientist's requests,
// 2026-12-13).
//
//   npm install playwright-core            (anywhere; then run from that folder, or set NODE_PATH)
//   node scripts/plot_check.js web2py http://localhost screenshots/some-folder
//   node scripts/plot_check.js next http://localhost:8881 screenshots/some-folder
//
// Needs a Chromium at /usr/bin/chromium (apt's chromium). Exit code 1 if a check fails.
const { chromium } = require('playwright-core');
const [frontend, base, shots] = process.argv.slice(2);
const pages = {
  web2py: { hist: '/hypatia/default/hist', density: '/hypatia/default/density', scatter: '/hypatia/default/launch', targets: '/hypatia/default/targets' },
  next: { hist: '/hist', density: '/density', scatter: '/scatter', targets: '/targets' },
};
// the histograms toggle of each of the three plots of the data, by its checkbox id (both frontends)
const histToggle = { scatter: 'show_scatter_hist', targets: 'show_targets_hist', density: 'show_xyhist' };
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
             svgHeight: plot.querySelector('svg.main-svg').getBoundingClientRect().height,
             // the fill under the map against the heat map's scale, and the map's axes' gridlines, as drawn
             background: (plot._fullLayout.shapes.find((s) => s.xref === 'x domain' && s.yref === 'y domain') || {}).fillcolor,
             zeroColor: plot._fullData.find((t) => t.type === 'histogram2d').colorscale[0][1],
             gridlines: [plot._fullLayout.xaxis.showgrid, plot._fullLayout.yaxis.showgrid,
                         plot._fullLayout.xaxis.zeroline, plot._fullLayout.yaxis.zeroline],
             plotBackground: plot._fullLayout.plot_bgcolor,
             strips: ['yaxis2', 'xaxis2'].map((a) => plot._fullLayout[a] && [plot._fullLayout[a].showline, plot._fullLayout[a].ticks]) };
  })()`);
  ok(`${frontend}: the histogram strips are white, as the other plots' (2026-12-06)`, density.plotBackground === 'white', density.plotBackground);
  ok(`${frontend}: the strips' count axes have a line and outside ticks, as the other plots' (2026-12-06)`,
    density.strips.every((s) => !s || (s[0] === true && s[1] === 'outside')), JSON.stringify(density.strips));
  ok(`${frontend}: the map's area is filled with the colour of a bin with no stars, so the map fills the view (2026-12-06)`,
    density.background === density.zeroColor, JSON.stringify({ background: density.background, zeroColor: density.zeroColor }));
  ok(`${frontend}: no gridlines or zero lines over the map`, density.gridlines.every((g) => g === false), JSON.stringify(density.gridlines));
  ok(`${frontend}: the Density Map has the "stars selected" title`, Boolean(density.title), JSON.stringify(density.title));
  ok(`${frontend}: the date note sits under the colour bar's title, not beside it`,
    density.note && density.barTitle && density.note.top >= density.barTitle.bottom, JSON.stringify({ note: density.note, barTitle: density.barTitle }));
  ok(`${frontend}: the note is inside the figure, whose box is as tall as it is`,
    density.note && density.note.bottom <= density.plot.bottom && Math.abs(density.svgHeight - (density.plot.bottom - density.plot.top)) <= 1,
    JSON.stringify({ note: density.note, plot: density.plot, svgHeight: density.svgHeight }));
  if (shots) await page.screenshot({ path: `${shots}/${frontend}-density-note.png` });

  // The three plots of the data, each with its histograms off and on. The plots show one view of the data: one
  // data area and one set of ranges for all three, the tick labels on the same pixels (the Density Map's own
  // tick length and frame width moved its labels 1 to 2 px, 2026-12-06). With the histograms on, the figure
  // keeps its size, so the settings form beside it stays where it is, and the data area is drawn smaller inside
  // it with the same shape (the project scientist's request, 2026-12-13; until then the figure grew by 143 px
  // each way, which pushed the form under the plot).
  const view = () => page.evaluate(() => {
    const plot = document.querySelector('.js-plotly-plot, .plotly-graph-div');
    const fl = plot._fullLayout; const x = fl.xaxis, y = fl.yaxis;
    const origin = plot.querySelector('svg.main-svg').getBoundingClientRect();
    const labels = (selector) => [...plot.querySelectorAll(selector)].map((t) => {
      const r = t.getBoundingClientRect();
      return [t.textContent, Math.round(r.left - origin.left), Math.round(r.top - origin.top)];
    });
    // the settings form: the box of its first field's heading ("Filter:")
    const heading = [...document.querySelectorAll('dt, label, legend, span, div')].find((e) => /^Filter:?$/.test(e.textContent.trim()));
    const box = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top)]; };
    const bins = ['xhist_bin_size', 'yhist_bin_size'].map((id) => document.getElementById(id))
      .filter((el) => el && el.getBoundingClientRect().width > 0).map((el) => Math.round(el.getBoundingClientRect().top));
    return { area: [Math.round(x._offset), Math.round(y._offset), Math.round(x._length), Math.round(y._length)],
             figure: [fl.width, fl.height], form: box(heading), bins,
             xrange: x.range.map((v) => +v.toFixed(6)), yrange: y.range.map((v) => +v.toFixed(6)),
             xlabels: labels('.xtick text'), ylabels: labels('.ytick text') };
  });
  const views = {};
  for (const kind of ['scatter', 'targets', 'density']) {
    await page.goto(base + pages[frontend][kind], { waitUntil: 'networkidle' });
    await drawn();
    const on = await page.isChecked('#' + histToggle[kind]);
    views[`${kind} histograms ${on ? 'on' : 'off'}`] = await view();
    await page.click('#' + histToggle[kind]);   // the toggle redraws the plot (the web2py page through its session)
    await page.waitForTimeout(2500);
    await drawn();
    views[`${kind} histograms ${on ? 'off' : 'on'}`] = await view();
    if (shots) await page.screenshot({ path: `${shots}/${frontend}-${kind}-histograms-${on ? 'off' : 'on'}.png` });
    await page.click('#' + histToggle[kind]);   // back as it was
    await page.waitForTimeout(1500);
  }
  // the area without the histograms: 650 by 509 px at x 70, y 50. With them: a strip of 130 px and a gap of 13
  // above it, so 366 px tall at y 193, and as wide as its shape makes it (366 * 650 / 509 = 467)
  const AREAS = { off: [70, 50, 650, 509], on: [70, 193, 467, 366] };
  const firstOf = {};
  for (const [name, one] of Object.entries(views)) {
    const kind = name.split(' ')[0], state = name.endsWith('on') ? 'on' : 'off';
    const first = firstOf[state] = firstOf[state] || one;
    const scatter = Object.values(views)[0];
    ok(`${frontend}: ${name}: the data area is ${AREAS[state][2]} by ${AREAS[state][3]} px at x ${AREAS[state][0]}, y ${AREAS[state][1]}`,
      JSON.stringify(one.area) === JSON.stringify(AREAS[state]), JSON.stringify(one.area));
    ok(`${frontend}: ${name}: the ranges are the scatter plot's`,
      JSON.stringify([one.xrange, one.yrange]) === JSON.stringify([scatter.xrange, scatter.yrange]), JSON.stringify([one.xrange, one.yrange]));
    ok(`${frontend}: ${name}: the tick labels lie on the same pixels as the first plot's with the histograms ${state}`,
      JSON.stringify([one.xlabels, one.ylabels]) === JSON.stringify([first.xlabels, first.ylabels]),
      JSON.stringify({ x: one.xlabels.slice(0, 2), y: one.ylabels.slice(0, 2), first: [first.xlabels.slice(0, 2), first.ylabels.slice(0, 2)] }));
    if (state === 'on') {
      const off = views[`${kind} histograms off`];
      ok(`${frontend}: ${kind}: the figure is the same size with the histograms on, and the settings form has not moved`,
        JSON.stringify(one.figure) === JSON.stringify(off.figure) && JSON.stringify(one.form) === JSON.stringify(off.form) && one.form !== null,
        JSON.stringify({ on: [one.figure, one.form], off: [off.figure, off.form] }));
      ok(`${frontend}: ${kind}: the data area keeps its shape (650 to 509) with the histograms on`,
        Math.abs(one.area[2] / one.area[3] - 650 / 509) < 0.005, (one.area[2] / one.area[3]).toFixed(4));
      // measured after a click on the toggle: the web2py page then showed the two boxes on one line (2026-12-13)
      ok(`${frontend}: ${kind}: the X and Y bin size boxes are on two lines`,
        one.bins.length === 2 && one.bins[1] - one.bins[0] >= 30, JSON.stringify(one.bins));
    }
  }

  // the histogram page's legend lies inside the plot area, in its top left corner: Plotly's default place, outside
  // the top right corner, was cut off by the figure's edge (the project scientist's report, 2026-12-13)
  await page.goto(base + pages[frontend].hist, { waitUntil: 'networkidle' });
  await drawn();
  const histLegend = await page.evaluate(() => {
    const plot = document.querySelector('.js-plotly-plot, .plotly-graph-div');
    const box = (el) => { const r = el.getBoundingClientRect(); return { left: Math.round(r.left), top: Math.round(r.top), right: Math.round(r.right), bottom: Math.round(r.bottom) }; };
    const legend = plot.querySelector('.legend'), area = plot.querySelector('.nsewdrag');
    return { legend: legend && box(legend), area: box(area), entries: [...plot.querySelectorAll('.legend .legendtext')].map((t) => t.textContent) };
  });
  ok(`${frontend}: the histogram's legend is whole, inside the plot area, in its left half`,
    histLegend.legend && histLegend.entries.length >= 2 && histLegend.legend.left >= histLegend.area.left && histLegend.legend.top >= histLegend.area.top
      && histLegend.legend.right <= (histLegend.area.left + histLegend.area.right) / 2 && histLegend.legend.bottom <= histLegend.area.bottom,
    JSON.stringify(histLegend));
  if (shots) await page.screenshot({ path: `${shots}/${frontend}-hist-legend.png` });

  // the hover labels with the histogram strips shown: the cursor on the first star's point brings up its name
  // (the Next.js labels threw on the strips' traces, and looked for the points 143 px too high, until 2026-12-07)
  await page.goto(base + pages[frontend].scatter, { waitUntil: 'networkidle' });
  await drawn();
  if (!(await page.isChecked('#' + histToggle.scatter))) { await page.click('#' + histToggle.scatter); await page.waitForTimeout(2500); await drawn(); }
  const pageErrors = [];
  page.on('pageerror', (e) => pageErrors.push(e.message));
  const star = await page.evaluate(() => {
    const plot = document.querySelector('.js-plotly-plot, .plotly-graph-div');
    const fl = plot._fullLayout, box = plot.getBoundingClientRect();
    // the first star's values from the drawn trace, where Plotly has decoded the web2py page's base64 arrays
    const c = plot.data.findIndex((t) => t.type === 'scattergl');
    const points = plot._fullData[c];
    if (c < 0 || !points.x || !points.x.length) return null;
    return { name: plot.data[c].text[0], x: box.left + fl.xaxis._offset + fl.xaxis.d2p(points.x[0]),
             y: box.top + fl.yaxis._offset + fl.yaxis.d2p(points.y[0]) };
  });
  let hovered = false;
  if (star) {
    await page.mouse.move(star.x - 40, star.y - 40);
    await page.mouse.move(star.x, star.y);
    await page.waitForTimeout(500);
    hovered = await page.evaluate((name) => [...document.querySelectorAll('b')].some((b) => b.textContent === name && b.offsetParent !== null), star.name);
    if (shots) await page.screenshot({ path: `${shots}/${frontend}-hover-strips.png` });
  }
  ok(`${frontend}: with the histogram strips shown, the cursor on a star brings up its label, with no script error`,
    Boolean(star) && hovered && pageErrors.length === 0, JSON.stringify({ star, hovered, pageErrors: pageErrors.slice(0, 1) }));
  await page.click('#' + histToggle.scatter);   // back as it was
  await page.waitForTimeout(1500);

  // the scatter plot with a z axis: the colour bar beside the plot, as tall as the data area, its title inside the
  // figure; the data area as it was (2026-12-06). The web2py page takes the z axis from its menu, the Next.js
  // page from its URL
  if (frontend === 'web2py') {
    await page.goto(base + pages.web2py.scatter, { waitUntil: 'networkidle' });
    await drawn();
    await page.click('#zaxis1-dropdown');
    await page.click('#zaxis1-teff');
    await page.waitForTimeout(2500);
  } else {
    await page.goto(base + pages.next.scatter + '?zaxis1=teff', { waitUntil: 'networkidle' });
  }
  await drawn();
  const coloured = await page.evaluate(`(() => {
    const box = ${box}; const plotText = ${plotText};
    const plot = document.querySelector('.js-plotly-plot, .plotly-graph-div');
    const fl = plot._fullLayout; const x = fl.xaxis, y = fl.yaxis;
    return { area: [Math.round(x._offset), Math.round(y._offset), Math.round(x._length), Math.round(y._length)],
             plot: box(plot), bar: box(plot.querySelector('.cbfills')), title: box(plotText(/Effective Temperature/)),
             ticks: [...plot.querySelectorAll('.cbaxis text')].map((t) => box(t)) };
  })()`);
  ok(`${frontend}: with a z axis the data area is still 650 by 509 px at x 70, y 50`,
    JSON.stringify(coloured.area) === JSON.stringify([70, 50, 650, 509]), JSON.stringify(coloured.area));
  ok(`${frontend}: the colour bar stands beside the plot, as tall as the data area, 20 px thick`,
    coloured.bar && coloured.bar.left >= coloured.plot.left + 70 + 650 + 10 && Math.abs((coloured.bar.bottom - coloured.bar.top) - 509) <= 2
      && Math.abs(coloured.bar.top - (coloured.plot.top + 50)) <= 2 && coloured.bar.right - coloured.bar.left >= 19,
    JSON.stringify({ bar: coloured.bar, plot: coloured.plot }));
  ok(`${frontend}: the colour bar's title and tick labels are drawn inside the figure`,
    coloured.title && coloured.title.right <= coloured.plot.right && coloured.ticks.length > 0 && coloured.ticks.every((t) => t.right <= coloured.plot.right),
    JSON.stringify({ title: coloured.title, ticks: coloured.ticks.slice(0, 2), plot: coloured.plot }));
  if (shots) await page.screenshot({ path: `${shots}/${frontend}-scatter-colorbar.png` });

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
