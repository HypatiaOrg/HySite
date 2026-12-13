#!/usr/bin/env python3
"""Check that a running HySite answers its main pages and API endpoints.

    python scripts/smoke_test.py http://localhost:8081           # the web2py frontend
    python scripts/smoke_test.py next http://localhost:8083      # the Next.js frontend

Two frontends share the API (nginx/default.conf): hypatiacatalog.com is the web2py frontend and
new.hypatiacatalog.com the Next.js one; for testing, web2py is on nginx's port 80 and the Next.js
frontend on its port 8082 (8081 and 8083 in the test stack). The first argument says which frontend's
pages to check, web2py when it is left out (the server's update job calls this with the address alone);
the API checks are the same for both.

Waits up to --wait seconds for the site to come up, then requests each URL through nginx and checks
the status code and the content. Exits with 1 if anything fails. Standard library only.

The checks are written for the sample database (mongo/test_data), but all except the
named-star check also pass against the full database.
"""
import argparse
import html
import http.cookiejar
import re
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# a star kept in the sample database by scripts/make_test_data.py (38 Vir); the API matches
# catalog names such as HIP or HD numbers, not common names
TEST_STAR = "HIP 62875"
# in a list of checks: forget the session cookie, like a new visitor
NEW_SESSION = "new session"

def bins_check(axis: str | None, **expected):
    """A check on the bins in an API response (api.web2py.density: start, end, size, mode, warning), as data
    rather than as a substring of the JSON: the fields named must have these values. axis picks one axis's
    bins ("xaxis", "yaxis") where the response has one per axis; None where it has the one set."""
    def problem(body: str) -> str | None:
        bins = json.loads(body).get("bins") or {}
        if axis:
            bins = bins.get(axis) or {}
        wrong = {key: bins.get(key) for key, value in expected.items() if bins.get(key) != value}
        return f"bins have {wrong}, expected {expected}" if wrong else None
    return problem


def axes_check(*axes: str, stars: int | None = None, named: str | None = None):
    """A check that a v2 data response carries each of these axes ("xaxis", "yaxis", "zaxis"), in its labels and
    in every star's values. Each value also has to be a number (not None). The count is the number of values,
    under both its names ("counts", which clients have read, and "count", which the API page documents); with
    stars, that many; with named, one of the stars has that text in its name."""
    def problem(body: str) -> str | None:
        data = json.loads(body)
        labels, values = data.get("labels") or {}, data.get("values") or []
        missing = [axis for axis in axes if axis not in labels]
        if missing:
            return f"labels {labels} lack {missing}"
        if not values:
            return "no values"
        bad = [axis for axis in axes if any(not isinstance(star.get(axis), (int, float)) for star in values)]
        if bad:
            return f"values lack a number for {bad}: {values[0]}"
        if data.get("counts") != len(values) or data.get("count") != len(values):
            return f"counts {data.get('counts')} and count {data.get('count')} for {len(values)} values"
        if stars is not None and len(values) != stars:
            return f"{len(values)} stars, not {stars}"
        if named is not None and not any(named in str(star.get("name")) for star in values):
            return f"no star named {named!r} among {[star.get('name') for star in values[:5]]}"
        return None
    return problem


def ranges_check(body: str) -> str | None:
    """A check that a frontend plot response (scatter, targets, density) carries, for its x and y axes, the plotted
    range the API decided: two numbers around the axis's values, padded by a tenth of their spread on each side
    (website_settings.AXIS_RANGE_MARGIN), and the axis type. The same rule over the same stars gives the three
    plots the same view (2026-12-06)."""
    data = json.loads(body)
    axes, outputs = data.get("axes") or {}, data.get("outputs") or {}
    for axis in ("xaxis", "yaxis"):
        plotted, axis_type = (axes.get(axis) or {}).get("range"), (axes.get(axis) or {}).get("type")
        values = [value for value in outputs.get(axis) or [] if isinstance(value, (int, float))]
        if not values:
            return f"no values on {axis}"
        if not (isinstance(plotted, list) and len(plotted) == 2 and all(isinstance(v, (int, float)) for v in plotted)):
            return f"{axis} range {plotted!r}"
        if axis_type != "linear":
            return f"{axis} type {axis_type!r}"
        low, high = min(values), max(values)
        pad = 0.1 * (high - low)
        if abs(plotted[0] - (low - pad)) > 1e-6 or abs(plotted[1] - (high + pad)) > 1e-6:
            return f"{axis} range {plotted} for values {low} to {high}"
    return None


def zero_color_check(body: str) -> str | None:
    """The density answer names the colour of a bin with no stars: the scale's first colour, which also colours
    the histograms (the map's plot area takes it beyond the bins, 2026-12-06)."""
    data = json.loads(body)
    scale = data.get('color_scale')
    first = scale[0][1] if isinstance(scale, list) else data.get('histogram_color')
    if data.get('zero_color') != first or data.get('histogram_color') != first:
        return f"zero_color {data.get('zero_color')!r} and histogram_color {data.get('histogram_color')!r} are not the scale's first colour {first!r}"
    return None


def plotly_figure(body: str) -> tuple[list, dict]:
    """The data and layout of the Plotly figure in a plot fragment, as objects: plotly.py writes them as the
    second and third arguments of Plotly.newPlot(<div id>, [data], {layout}, {config})."""
    start = body.index('Plotly.newPlot(')
    decoder = json.JSONDecoder()
    position = body.index('[', start)
    data, end = decoder.raw_decode(body, position)
    layout, _ = decoder.raw_decode(body, body.index('{', end))
    return data, layout


def marginal_histograms(body: str) -> str | None:
    """The plot carries its histograms along the axes: a histogram trace on the second y axis (the top one) and
    one on the second x axis (the side one)."""
    data, _ = plotly_figure(body)
    axes = {(t.get('xaxis', 'x'), t.get('yaxis', 'y')) for t in data if t.get('type') == 'histogram'}
    if not {('x', 'y2'), ('x2', 'y')} <= axes:
        return f'histogram traces on {sorted(axes)}, not along both axes'
    return None


def tick_font_size(body: str) -> str | None:
    """The plot's axes take the 16 px tick font the template gives every plot."""
    _, layout = plotly_figure(body)
    sizes = {name: layout.get(name, {}).get('tickfont', {}).get('size') for name in ('xaxis', 'yaxis')}
    if any(size != 16 for size in sizes.values()):
        return f'tick font sizes {sizes}, not 16'
    return None


def gridlines(on: bool):
    """A check that the figure's x and y axes draw gridlines, or draw none."""
    def check(body: str) -> str | None:
        _, layout = plotly_figure(body)
        drawn = {name: layout.get(name, {}).get('showgrid') for name in ('xaxis', 'yaxis')}
        if any(value is not on for value in drawn.values()):
            return f'showgrid {drawn} where {on} was wanted'
        return None
    return check


def same_axis_style(body: str) -> str | None:
    """The Density Map's data axes carry no tick length or line width of their own: they draw as the Scatter
    plot's axes, so the tick labels of the three plots lie on the same pixels (2026-12-06)."""
    _, layout = plotly_figure(body)
    for name in ('xaxis', 'yaxis'):
        own = sorted({'ticklen', 'tickwidth', 'linewidth'} & set(layout.get(name, {})))
        if own:
            return f"the density figure's {name} sets {own}, which moves its tick labels off the scatter plot's"
    return None


def zero_fill(body: str) -> str | None:
    """The map's area is filled under the bins with the colour of a bin with no stars (HyPurple's first colour),
    a rectangle over the axes' domain, so the map fills the view beyond the bins without a border (2026-12-06)."""
    data, layout = plotly_figure(body)
    first = next(t for t in data if t['type'] == 'histogram2d')['colorscale'][0][1]
    shapes = [s for s in layout.get('shapes', []) if s.get('xref') == 'x domain' and s.get('yref') == 'y domain']
    if not shapes or shapes[0].get('fillcolor') != first or shapes[0].get('layer') != 'below':
        return f"no rectangle under the map in the scale's first colour {first!r}: {shapes!r}"
    # the histogram strips white, as the other plots' (the owner's choice, 2026-12-06)
    if layout.get('plot_bgcolor') != 'white':
        return f"plot background {layout.get('plot_bgcolor')!r}, not white"
    # and their count axes drawn as the other plots' strips: a black line with the ticks outside
    for name in ('yaxis2', 'xaxis2'):
        axis = layout.get(name)
        if axis and (axis.get('showline') is not True or axis.get('ticks') != 'outside'):
            return f'{name} is not drawn as the other plots\' strips: {axis!r}'
    return None


def hist_check(body: str) -> str | None:
    """A check that a v2 data response in histogram mode is the histogram the API page describes: a count, the
    x axis label, and the three arrays, with one more edge than there are bins."""
    data = json.loads(body)
    if not isinstance(data.get("count"), int):
        return f"count {data.get('count')!r}"
    if "xaxis" not in (data.get("labels") or {}):
        return f"labels {data.get('labels')} lack xaxis"
    bins_all, bins_hosts, edges = data.get("all_hypatia"), data.get("exo_hosts"), data.get("edges")
    if not (isinstance(bins_all, list) and isinstance(bins_hosts, list) and isinstance(edges, list)):
        return "all_hypatia, exo_hosts and edges are not all lists"
    if not bins_all or len(bins_all) != len(bins_hosts) or len(edges) != len(bins_all) + 1:
        return f"{len(bins_all)} bins for all, {len(bins_hosts)} for hosts, {len(edges)} edges"
    return None


def page_text(body: str) -> str:
    """A page's HTML as text: the entities decoded (so "&amp;" reads "&"), the comments React puts between
    adjacent pieces of text removed, and the JSON escapes of a Next.js page's data undone."""
    return html.unescape(re.sub(r"<!--.*?-->", "", body)).replace("\\u0026", "&")


def mentions(*words: str):
    """A check that a page's text says each of the words."""
    def problem(body: str) -> str | None:
        text = page_text(body)
        missing = [word for word in words if word not in text]
        return f"the page does not mention {missing}" if missing else None
    return problem


def self_hosted(body: str) -> str | None:
    """A check that a page loads every script and stylesheet from the site itself, so the site depends on no
    content delivery network (the owner's choice, 2026-12-06; select2 came from cdnjs.cloudflare.com before).
    Google Analytics is the one outside script the page keeps."""
    tags = re.findall(r'<(?:script|link)\b[^>]*?(?:src|href)="(https?://[^"]+)"', body)
    outside = [url for url in tags if not url.startswith('https://www.googletagmanager.com/')]
    return f"scripts or stylesheets loaded from outside the site: {outside}" if outside else None


# (path, what the response must be[, form data to POST]): "json" parses as non-empty JSON, "found" is
# JSON for a star the API found, "png" is an image, a function is given the response's text and returns what
# is wrong or None, any other string must appear in the page
NEXT_CHECKS = [
    # the home page, with the counts from the API (the sample database has planet hosts)
    ("/", "Hypatia Catalog"),
    ("/", "/_next/static/"),
    ("/", "planet hosts"),
    # the text pages, and their web2py addresses, which nginx redirects to them on this host
    ("/help", "GETTING STARTED"),
    # the Help page links the two GitHub issue forms (.github/ISSUE_TEMPLATE)
    ("/help", mentions("issues/new?template=bug_report.yml", "issues/new?template=feature_request.yml")),
    ("/hypatia/default/help", "/_next/static/"),
    ("/about", "ABOUT DATA AND HYPATIA"),
    ("/about", "Henry-Draper catalog name"),
    ("/hypatia/default/about", "/_next/static/"),
    ("/acknowledgements", "ACKNOWLEDGMENTS"),
    ("/hypatia/default/credits", "/_next/static/"),
    ("/api", "Hypatia Catalog API"),
    ("/nea", "NASA Exoplanet Archive"),
    ("/hypatia/default/nea", "/_next/static/"),
    ("/hypatia/default/table", "planet hosts"),
    # the plot pages: the page, its old address, and the data the page fetches through its route handler
    # (frontend/app/data), posted as JSON the way the page does
    ("/scatter", "/_next/static/"),
    ("/targets", "/_next/static/"),
    ("/hist", "/_next/static/"),
    ("/density", "/_next/static/"),
    ("/hypatia/default/launch", "/_next/static/"),
    ("/hypatia/default/targets", "/_next/static/"),
    ("/hypatia/default/hist", "/_next/static/"),
    ("/hypatia/default/density", "/_next/static/"),
    ("/data/scatter", "json", {"xaxis1": "Fe", "yaxis1": "Si"}),
    # changed settings change the plot: the axis label the API returns
    ("/data/scatter", "[Ca/H]", {"xaxis1": "Ca", "xaxis2": "H", "yaxis1": "Ti", "yaxis2": "H", "xaxislog": "true"}),
    # up to ten filters (three fixed rows until October 2026): the settings model lists the tenth, and a request
    # with four of them is answered
    ("/hypatia/api/frontend/settings/", "filter10_1"),
    ("/data/scatter", "json", {"xaxis1": "Fe", "yaxis1": "Si", "filter1_1": "teff", "filter1_3": "5000", "filter1_4": "6000",
                               "filter2_1": "dist", "filter2_4": "100", "filter3_1": "Fe", "filter3_3": "-1",
                               "filter4_1": "logg", "filter4_3": "4"}),
    ("/scatter?filter1_1=teff&filter1_3=5000&filter2_1=dist&filter2_4=100&filter3_1=Fe&filter3_3=-1&filter4_1=logg&filter4_3=4",
     "/_next/static/"),
    ("/data/targets", "json", {"xaxis1": "Fe", "yaxis1": "Si", "show_all": "true", "show_thin_disk": "true"}),
    ("/data/hist", "json", {"xaxis1": "Fe"}),
    ("/data/table", "star_id", {"tablecols": "names,Fe,C"}),
    # the route handler refuses a body that is not an object (it answered 500 to null until 2026-12-07)
    ("/data/scatter", 400, "null"), ("/data/scatter", 400, "[1]"), ("/data/scatter", 400, "not json"),
    # the API's 400 and its message come through the route handler as plain text (its 5xx answers do not, since
    # 2026-12-07: route.test.ts stands the API in for that; an API failure cannot be asked for from here)
    ("/data/scatter", (400, "text/plain"), {"xaxis1": "notaparam"}),
    ("/data/table", (400, "text/plain"), {"tablecols": "stellar", "sort": "nonexistent"}),
    # the density data: the defaults, then its own settings changed (bin sizes by keyword and by number,
    # another colour scale, the marginal histograms off)
    ("/data/density", "json", {"xaxis1": "Fe", "yaxis1": "Si", "show_xyhist": "true"}),
    ("/data/density", '"mode": "error"', {"xaxis1": "Fe", "yaxis1": "Si", "xhist_bin_size": "error", "yhist_bin_size": "0.05",
                                          "color_palette": "Viridis", "show_xyhist": "false"}),
    # the scatter and targets data carry the bins of the optional histograms along the axes; the "error" rule with a
    # menu choice that has no error (Spectral Type) carries the API's warning, which the page shows by the bin size box
    ("/data/scatter", bins_check("xaxis", mode="number", size=0.1), {"xaxis1": "Fe", "yaxis1": "Si", "xhist_bin_size": "0.1"}),
    ("/data/targets", bins_check("yaxis", mode="std dev"), {"xaxis1": "Fe", "yaxis1": "Si", "show_all": "true"}),
    ("/data/density", bins_check("xaxis", mode="std dev", warning="Please plot Spectral Type Number"),
     {"xaxis1": "sptype", "yaxis1": "Si", "xhist_bin_size": "error"}),
    # a width too narrow for the bin cap: the page puts the width the API used into the box (bins "adjusted")
    ("/data/hist", bins_check(None, mode="number", adjusted="widened"), {"xaxis1": "Fe", "hist_bin_size": "0.00001"}),
]

WEB2PY_CHECKS = [
    # web2py frontend pages
    # the table page first, with no session: it answered 500 to a visitor no plot page had set up (found 2026-12-05)
    (NEW_SESSION, None),
    ("/hypatia/default/table", "<table"),
    ("/", "Hypatia Catalog"),
    # each .load fragment needs the session settings its parent page makes, so the parent comes first
    ("/hypatia/default/launch", "Hypatia Catalog"),
    # the page's scripts and stylesheets are the site's own, select2 among them (self-hosted since 2026-12-06)
    ("/hypatia/default/launch", self_hosted),
    ("/hypatia/static/js/select2.min.js", "Select2 4.0.13"),
    ("/hypatia/static/css/select2.min.css", ".select2-container"),
    ("/hypatia/default/graph.load", "plotly-graph-div"),
    # a parameter menu is served for the ids the pages use, with the id in its buttons as it is; any other id is
    # refused, since it went into the markup unescaped (a reflected XSS until 2026-12-07)
    ("/hypatia/default/dropdown.load?id=xaxis&value1=Fe&value2=H", "id='xaxis1-Fe'"),
    ("/hypatia/default/dropdown.load?id=%27%3E%3Cb%3Ex%3C%2Fb%3E&value1=Fe&value2=H", 400),
    # the axis labels are drawn at the size the Bokeh plots used (once shipped at 2 pixels: invisible)
    ("/hypatia/default/graph.load", tick_font_size),
    ("/hypatia/default/hist", "Hypatia Catalog"),
    ("/hypatia/default/graph_hist.load", "plotly-graph-div"),
    # a fresh session draws no gridlines, as its unchecked box says (a None toggle left plotly's template default,
    # gridlines on, until the box was used once: found 2026-12-06); the box on, then off again
    ("/hypatia/default/graph_hist.load", gridlines(False)),
    ("/hypatia/default/graph_hist.load", gridlines(True), {"gridlines": "on", "toggle_vars": "gridlines"}),
    ("/hypatia/default/graph_hist.load", gridlines(False), {"toggle_vars": "gridlines"}),
    # the histogram page's bin size: a typed width, then the default rule again
    ("/hypatia/default/graph_hist.load", "plotly-graph-div", {"hist_bin_size": "0.5"}),
    ("/hypatia/default/graph_hist.load", "plotly-graph-div", {"hist_bin_size": ""}),
    # a width too narrow for the bin cap: the page shows the API's note by the box and puts the width used into the
    # box; then the default rule again
    ("/hypatia/default/graph_hist.load", "bin maximum", {"hist_bin_size": "0.00001"}),
    ("/hypatia/default/graph_hist.load", 'var sizes = {"hist_bin_size": "', {"hist_bin_size": "0.00001"}),
    ("/hypatia/default/graph_hist.load", "plotly-graph-div", {"hist_bin_size": ""}),
    # the density page (the plotly branch): the plot is a Plotly figure; then its own settings changed
    # (bin sizes by keyword and by number, another colour scale, the marginal histograms off)
    ("/hypatia/default/density", "Hypatia Catalog"),
    ("/hypatia/default/graph_density.load", "plotly-graph-div"),
    # the map fills its view (zero_fill) and its axes draw as the other plots' (same_axis_style), 2026-12-06
    ("/hypatia/default/graph_density.load", zero_fill),
    ("/hypatia/default/graph_density.load", same_axis_style),
    ("/hypatia/default/graph_density.load", "plotly-graph-div",
     {"xhist_bin_size": "error", "yhist_bin_size": "0.05", "color_palette": "Viridis", "toggle_vars": "show_xyhist"}),
    # the "error" rule with a menu choice that has no error (Spectral Type): the fragment shows the API's warning
    # next to the bin size box (the API binned by the standard deviation instead); then the default axis and rule
    # again (settings stay in the session). The axis changes first, on its own, since a changed axis empties its
    # bin size box, and the keyword is typed after, as on the page
    ("/hypatia/default/graph_density.load", "plotly-graph-div", {"xaxis1": "sptype", "xaxis2": "H"}),
    ("/hypatia/default/graph_density.load", "Please plot Spectral Type Number", {"xhist_bin_size": "error"}),
    ("/hypatia/default/graph_density.load", "plotly-graph-div",
     {"xaxis1": "Fe", "xaxis2": "H", "xhist_bin_size": "", "yhist_bin_size": ""}),
    ("/hypatia/default/targets", "Hypatia Catalog"),
    ("/hypatia/default/graph_targets.load", "plotly-graph-div"),
    # the scatter and targets plots with their histograms along the axes (the toggle on, a bin size typed), then
    # off again
    ("/hypatia/default/graph.load", marginal_histograms,
     {"show_scatter_hist": "on", "xhist_bin_size": "0.1", "toggle_vars": "show_scatter_hist"}),
    ("/hypatia/default/graph.load", "plotly-graph-div", {"toggle_vars": "show_scatter_hist"}),
    ("/hypatia/default/graph_targets.load", marginal_histograms,
     {"show_targets_hist": "on", "toggle_vars": "show_targets_hist"}),
    ("/hypatia/default/graph_targets.load", "plotly-graph-div", {"toggle_vars": "show_targets_hist"}),
    # the histograms along a logarithmic axis use Plotly's own bins, and the page says so next to the bin size box
    # (a stellar parameter on a log x axis, the histograms on); then the default axis and the toggles off again
    ("/hypatia/default/graph.load", "Logged bins chosen automatically",
     {"xaxis1": "teff", "xaxis2": "H", "show_scatter_hist": "on", "xaxislog": "on",
      "toggle_vars": "show_scatter_hist,xaxislog"}),
    ("/hypatia/default/graph.load", "plotly-graph-div",
     {"xaxis1": "Fe", "xaxis2": "H", "toggle_vars": "show_scatter_hist,xaxislog"}),
    ("/hypatia/default/table", "<table"),
    ("/hypatia/default/table.load", "<table"),
    # a bin size typed for one parameter is put back to the default when that axis changes (the science team's
    # request, issue #56): the fragment's "sizes" tell the page to empty the x box, and the y box keeps its width
    ("/hypatia/default/graph_density.load", "plotly-graph-div",
     {"xaxis1": "Fe", "xaxis2": "H", "yaxis1": "Si", "yaxis2": "H", "xhist_bin_size": "0.2", "yhist_bin_size": "0.3"}),
    ("/hypatia/default/graph_density.load", '"xhist_bin_size": ""',
     {"xaxis1": "teff", "xaxis2": "H", "yaxis1": "Si", "yaxis2": "H", "xhist_bin_size": "0.2", "yhist_bin_size": "0.3"}),
    ("/hypatia/default/density", 'value="0.3"'),
    ("/hypatia/default/graph_density.load", "plotly-graph-div",
     {"xaxis1": "Fe", "xaxis2": "H", "xhist_bin_size": "", "yhist_bin_size": ""}),
    ("/hypatia/default/help", "GETTING STARTED"),
    # the Help page links the two GitHub issue forms (.github/ISSUE_TEMPLATE)
    ("/hypatia/default/help", mentions("issues/new?template=bug_report.yml", "issues/new?template=feature_request.yml")),
    ("/hypatia/default/about", "ABOUT DATA AND HYPATIA"),
    ("/hypatia/default/credits", "ACKNOWLEDGMENTS"),
    ("/hypatia/default/nea", "NASA Exoplanet Archive"),
    ("/api", "Hypatia Catalog API"),
    # changing the plot settings (last, since the new settings stay in the session) must change the plot. Posted the way the page's jQuery does it, with
    # "; charset=UTF-8" in the content type, which some web2py versions ignored (HySite issue #32)
    # (the axis label "[Ca/H]" as Plotly's HTML writes it, with the slash escaped)
    ("/hypatia/default/graph.load", "[Ca\\u002fH]", {"xaxis1": "Ca", "xaxis2": "H", "yaxis1": "Ti", "yaxis2": "H",
                                                      "toggle_vars": "gridlines,xaxislog,yaxislog"}),
    # after a change on the scatter page, the targets page must still show its default lists (issue #40);
    # with no data the response has no plot
    ("/hypatia/default/targets", "Hypatia Catalog"),
    ("/hypatia/default/graph_targets.load", "plotly-graph-div"),
]

# the API, the same on both hosts
API_CHECKS = [
    # homepage plot, drawn from the database when the backend starts
    ("/hypatia/api/static/plots/abundances.png", "png"),
    ("/hypatia/api/", "Hypatia"),
    ("/hypatia/api/v2/solarnorm/", "json"),
    ("/hypatia/api/v2/element/", "json"),
    ("/hypatia/api/v2/catalog/", "json"),
    ("/hypatia/api/v2/nea/", "json"),
    (f"/hypatia/api/v2/star/?name={urllib.request.quote(TEST_STAR)}", "found"),
    # the data endpoint answers with the scatter plot's values when no mode is sent (the API page's own example),
    # so the y axis has to be there, and the z axis and an element-ratio denominator when asked for (issue #56)
    # a parameter name the catalog does not know is answered with a 400 and a message (a 500 until 2026-12-07)
    ("/hypatia/api/v2/data/?xaxis1=notaparam&yaxis1=Si", 400),
    ("/hypatia/api/frontend/scatter/?xaxis1=notaparam", 400),
    ("/hypatia/api/frontend/scatter/?xaxis1=Fe&xaxis2=notaparam", 400),
    ("/hypatia/api/frontend/scatter/?filter1_1=notaparam&filter1_3=1", 400),
    ("/hypatia/api/frontend/targets/?yaxis1=notaparam", 400),
    ("/hypatia/api/frontend/density/?xaxis1=notaparam", 400),
    ("/hypatia/api/frontend/hist/?xaxis1=notaparam", 400),
    ("/hypatia/api/web2py/table/?requested_elements=notaparam", 400),
    # a sort field that is not a column of the table is a 400 as well, on both forms of the table (a 500 until
    # 2026-12-07); sorting by a column still works
    ("/hypatia/api/web2py/table/?tablecols=stellar&sort=nonexistent", (400, "text/plain")),
    ("/hypatia/api/web2py/table/?requested_stellar_params=teff&sort=nonexistent", (400, "text/plain")),
    ("/hypatia/api/web2py/table/?tablecols=stellar&sort=teff&reverse=true", "json"),
    # the composition endpoint's 400s are plain text: a message that quoted the request was served as HTML (a
    # reflected XSS until 2026-12-07); an element it does not know is a 400 too, not a 500
    (f"/hypatia/api/v2/composition/?name={urllib.request.quote(TEST_STAR)}&element=Fe", "json"),
    ("/hypatia/api/v2/composition/?name=HIP1&element=Fe&solarnorm=%3Cb%3Ex%3C%2Fb%3E", (400, "text/plain")),
    ("/hypatia/api/v2/composition/?name=HIP1&element=%3Cb%3Ex%3C%2Fb%3Eii", (400, "text/plain")),
    ("/hypatia/api/v2/composition/?name=HIP1&element=Xx", (400, "text/plain")),
    ("/hypatia/api/v2/composition/?name=HIP1", (400, "text/plain")),
    ("/hypatia/api/v2/data/?xaxis1=Fe&yaxis1=Si", axes_check("xaxis", "yaxis")),
    ("/hypatia/api/v2/data/?xaxis1=Fe&yaxis1=Mg&yaxis2=Fe&zaxis1=teff", axes_check("xaxis", "yaxis", "zaxis")),
    ("/hypatia/api/v2/data/?xaxis1=Fe&yaxis1=Si&mode=scatter", axes_check("xaxis", "yaxis")),
    # the same parameter on two axes is two axes of data, not one (the answer once lost an axis whenever two
    # shared a database field: [Fe/H] against [Fe/H], or [Fe/H] on x and as the colour; found 2026-12-06)
    ("/hypatia/api/v2/data/?xaxis1=Fe&yaxis1=Fe", axes_check("xaxis", "yaxis")),
    ("/hypatia/api/v2/data/?xaxis1=Fe&yaxis1=Si&zaxis1=Fe", axes_check("xaxis", "yaxis", "zaxis")),
    ("/hypatia/api/v2/data/?xaxis1=teff&yaxis1=teff", axes_check("xaxis", "yaxis")),
    # a star list with star_action=only answers with those stars alone, every axis there
    (f"/hypatia/api/v2/data/?xaxis1=Fe&yaxis1=Fe&star_action=only&star_list={urllib.request.quote(TEST_STAR)}",
     axes_check("xaxis", "yaxis", stars=1, named="38 Vir")),
    ("/hypatia/api/v2/data/?xaxis1=Fe&mode=hist", hist_check),
    ("/hypatia/api/stats/histogram/", "json"),
    ("/hypatia/api/planets/", "json"),
    ("/hypatia/api/metadata/solarnorms/", "json"),
    ("/hypatia/api/db/summary/", "json"),
    ("/hypatia/api/web2py/table/?elements=Fe&elements=C", "json"),
    # the frontend API's density data (api.web2py.density): the points, the bins of each axis, the colours
    ("/hypatia/api/frontend/density/?xaxis1=Fe&yaxis1=Si", "json"),
    # the three plots' endpoints carry the plotted range of each axis, by one rule, so the plots share one view
    ("/hypatia/api/frontend/scatter/?xaxis1=Fe&yaxis1=Si", ranges_check),
    ("/hypatia/api/frontend/targets/?xaxis1=Fe&yaxis1=Si", ranges_check),
    ("/hypatia/api/frontend/density/?xaxis1=Fe&yaxis1=Si", ranges_check),
    ("/hypatia/api/frontend/density/?xaxis1=Fe&yaxis1=Si", zero_color_check),
    ("/hypatia/api/frontend/hist/?xaxis1=Fe&hist_bin_size=error", "json"),
    # a stellar parameter's "error" bins from the hand-set table (api.web2py.density.PARAMETER_ERRORS: 150 K; the bin
    # count cap, MAX_BINS, would only widen them over a 30,000 K range), and for a menu choice without an error (Disk)
    # the fallback to the standard deviation with its warning, instead of a failure
    ("/hypatia/api/frontend/hist/?xaxis1=teff&hist_bin_size=error", bins_check(None, mode="error", size=150.0)),
    ("/hypatia/api/frontend/density/?xaxis1=disk&yaxis1=Fe&xhist_bin_size=error",
     bins_check("xaxis", mode="std dev", warning="Please plot Disk Number")),
    # a typed bin size that is not a width ("nan" once failed the request; "inf", zero and negatives are no better)
    # means the default rule
    ("/hypatia/api/frontend/hist/?xaxis1=Fe&hist_bin_size=nan", bins_check(None, mode="std dev")),
    ("/hypatia/api/frontend/hist/?xaxis1=Fe&hist_bin_size=inf", bins_check(None, mode="std dev")),
    ("/hypatia/api/frontend/density/?xaxis1=Fe&yaxis1=Si&xhist_bin_size=-1&yhist_bin_size=0",
     bins_check("yaxis", mode="std dev")),
    # a width the range cannot hold is changed and the bins say so: too narrow for the bin cap, or wider than the range
    ("/hypatia/api/frontend/hist/?xaxis1=Fe&hist_bin_size=0.00001", bins_check(None, mode="number", adjusted="widened")),
    ("/hypatia/api/frontend/hist/?xaxis1=Fe&hist_bin_size=1000", bins_check(None, mode="number", adjusted="cut")),
]


def documentation_checks(frontend: str, base_url: str) -> list[tuple]:
    """The site's documentation against the build it describes: the Help page names every bin size keyword
    and solar normalization the API offers (it reads them from the API, so this guards the wording around
    them) and says "multiple catalogs" where it once showed the count (the science team's words, issue #56);
    the About page describes the table's columns as the table has them; and every example address on the API
    page answers with JSON, the star example with a star the catalog has."""
    settings = json.loads(fetch(base_url + "/hypatia/api/frontend/settings/")[1])
    norms = json.loads(fetch(base_url + "/hypatia/api/v2/solarnorm/")[1])
    help_words = (settings["fields"]["xhist_bin_size"]["keywords"]
                  + [f'{norm["author"]} ({norm["year"]})' for norm in norms if norm["year"]]
                  + ["by multiple catalogs", "Normalize the histogram"])

    def api_examples_answer(body: str) -> str | None:
        """Every example address with a query answers with JSON; a bare endpoint address may also ask for
        parameters. The star example answers for each name it asks about, found or not: the page explains that
        one of its names (HIP 12345) is not in the catalog, and the others are not in the sample database."""
        addresses = sorted(set(re.findall(r"/hypatia/api/v2/[A-Za-z0-9_/?=&%.-]+", page_text(body))))
        if not any("?" in address for address in addresses):
            return "no example addresses found on the API page"
        problems = []
        for address in addresses:
            status, answer = fetch(base_url + address)
            try:
                data = json.loads(answer)
            except ValueError:
                data = None
            if "?" not in address:
                if status not in (200, 400):
                    problems.append(f"{address}: HTTP {status}")
            elif status != 200 or not data:
                problems.append(f"{address}: HTTP {status}, {answer[:60]!r}")
            elif "/star/" in address and not all("status" in star and "requested_name" in star for star in data):
                problems.append(f"{address}: an entry without a status or the name asked for")
        return "; ".join(problems) if problems else None

    def encoding_examples(body: str) -> str | None:
        """Every "'name' should be 'encoded'" sentence encodes the name it names: the composition example once
        said 'HIP 32970' should be 'HIP%2012345' (found by a code review, 2026-12-06). The Python examples'
        name lists are quoted strings, as Python wants them."""
        text = page_text(body)
        problems = []
        for name, encoded in re.findall(r"'([^']+)' should be '([^']+)'", text):
            if encoded != urllib.parse.quote(name):
                problems.append(f"'{name}' should be {urllib.parse.quote(name)!r}, the page says {encoded!r}")
        for names in re.findall(r'"name": \[([^\]]*)\]', text):
            if re.search(r'(^|,)\s*[^"\s]', names):
                problems.append(f'an unquoted name in "name": [{names}]')
        return "; ".join(problems) if problems else None

    help_page, about_page, api_page = (
        ("/help", "/about", "/api") if frontend == "next" else ("/hypatia/default/help", "/hypatia/default/about", "/hypatia/default/api"))
    # the id of the Help page's section on reporting a problem or requesting a feature, on each site
    issues_anchor = "issues" if frontend == "next" else "h.issue-reports"

    def help_links_arrive(body: str) -> str | None:
        """Every link to a section of the Help page names a heading the Help page has: the API page sends
        visitors to the section on reporting a problem or requesting a feature (the owner's request,
        2026-12-13), and a renamed heading id would leave the link at the top of the page."""
        anchors = set(re.findall(r'href="' + re.escape(help_page) + r'#([^"]+)"', body))
        if issues_anchor not in anchors:
            return "no link to the Help page's section on reporting a problem"
        help_body = fetch(base_url + help_page)[1].decode()
        missing = sorted(anchor for anchor in anchors if f'id="{anchor}"' not in help_body)
        return f"the Help page has no heading with the id {missing}" if missing else None

    return [
        (api_page, help_links_arrive),
        (help_page, mentions(*help_words)),
        (about_page, mentions("mas/yr", "planetary radius", "planetary orbital inclination")),
        (api_page, api_examples_answer),
        (api_page, encoding_examples),
    ]


def figure_settings_checks(frontend: str, base_url: str) -> list[tuple]:
    """The sizes and places of the figures are the website's settings (hypatia/configs/website_settings.py, the
    section "the figures", since the review of 2026-12-13): the settings endpoint serves a number under every
    name, and the web2py Scatter plot's figure is drawn with them, not with a copy the frontend keeps (the Next.js
    figures are drawn in the browser: scripts/plot_check.js reads their sizes there)."""
    names = ['plot_width', 'plot_height', 'plot_margin_left', 'axis_font_size', 'data_height', 'margin_top',
             'margin_right', 'margin_bottom', 'histogram_strip', 'histogram_gap', 'histogram_margin_right', 'histogram_opacity',
             'colorbar_side', 'colorbar_side_gap', 'colorbar_thickness', 'legend_row', 'legend_per_row',
             'density_bottom', 'colorbar_gap']

    def served(body: str) -> str | None:
        figure = json.loads(body).get('figure') or {}
        wrong = [name for name in names
                 if isinstance(figure.get(name), bool) or not isinstance(figure.get(name), (int, float))]
        extra = sorted(set(figure) - set(names))
        if wrong or extra:
            return f'the figure settings without a number: {wrong}; not known to this check: {extra}'
        return None

    def drawn_with_them(body: str) -> str | None:
        figure = json.loads(fetch(base_url + '/hypatia/api/frontend/settings/')[1])['figure']
        _, layout = plotly_figure(body)
        drawn = dict(plot_margin_left=layout['margin']['l'], margin_top=layout['margin']['t'],
                     axis_font_size=layout['xaxis']['tickfont']['size'])
        differ = {name: (value, figure[name]) for name, value in drawn.items() if value != figure[name]}
        return f'drawn and served values differ: {differ}' if differ else None

    checks = [('/hypatia/api/frontend/settings/', served)]
    if frontend == 'web2py':
        checks.append(('/hypatia/default/graph.load', drawn_with_them))
    return checks


def large_request_checks(frontend: str, base_url: str) -> list[tuple]:
    """The largest requests the plot and table pages make: every catalog selected, and a long pasted
    star list. web2py posts them to its own page, which passes them to the API in a URL inside the
    network (gunicorn allows any length; nginx once failed above 4 KB); the Next.js page posts them to
    its route handler, and a page URL with the same settings (a shared link) must be answered too:
    nginx and Node allow 64 KB."""
    catalog_ids = [catalog["id"] for catalog in json.loads(fetch(base_url + "/hypatia/api/v2/catalog/")[1])]
    # the test star (38 Vir) plus 999 more names: about 12 KB, a realistic paste from a target list
    star_list = "; ".join([TEST_STAR] + [f"HIP {number}" for number in range(1, 1000)])
    if frontend == "web2py":
        checkboxes = {"show_all": "on", "show_thin_disk": "on", "show_thick_disk": "on"}
        return [
            # a new visitor, so settings saved by the checks above don't change these results
            (NEW_SESSION, None),
            ("/hypatia/default/launch", "Hypatia Catalog"),
            ("/hypatia/default/graph.load", "plotly-graph-div", {"catalogs": catalog_ids, "cat_action": "only", **checkboxes}),
            # the star list is entered with the plot settings, then the table shows those stars
            ("/hypatia/default/graph.load", '$("#graph")', {"star_list": star_list, "star_action": "only", **checkboxes}),
            ("/hypatia/default/table.load", "38 Vir"),
        ]
    return [
        ("/data/scatter", "json", {"catalogs": ";".join(catalog_ids), "cat_action": "only"}),
        ("/data/scatter", "json", {"star_list": star_list, "star_action": "only"}),
        # the table of those stars
        ("/data/table", "38 Vir", {"star_list": star_list, "star_action": "only", "tablecols": "names,Fe"}),
        # the same star list in a page URL
        ("/scatter?" + urllib.parse.urlencode({"star_list": star_list, "star_action": "only"}), "/_next/static/"),
    ]


# keeps cookies (web2py's session) between requests, like a browser
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def new_session() -> None:
    global opener
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def fetch(url: str, data: dict | str | None = None) -> tuple[int, bytes]:
    status, _, body = fetch_response(url, data)
    return status, body


def fetch_response(url: str, data: dict | str | None = None) -> tuple[int, dict, bytes]:
    """The status, the headers (lower-case names) and the body of the answer."""
    request = urllib.request.Request(url)
    if isinstance(data, str):
        # a body as written, for what the Next.js route handler must refuse
        request = urllib.request.Request(url, data=data.encode(), headers={"Content-Type": "application/json"})
    elif data is not None and "/data/" in url:
        # the Next.js pages post their settings as JSON to their route handler
        request = urllib.request.Request(url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    elif data is not None:
        request = urllib.request.Request(url, data=urllib.parse.urlencode(data, doseq=True).encode(), headers={
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "X-Requested-With": "XMLHttpRequest"})
    try:
        with opener.open(request, timeout=120) as response:
            return response.status, {name.lower(): value for name, value in response.headers.items()}, response.read()
    except urllib.error.HTTPError as error:
        return error.code, {name.lower(): value for name, value in error.headers.items()}, error.read()


def check(base_url: str, path: str, expect, data: dict | str | None = None) -> str | None:
    """None if the check passes, otherwise what went wrong. expect is a substring of the body, "json" or
    "found" for a JSON answer, a callable on the body, the HTTP status an answer must have, or a (status,
    content type) pair: the status and the start of the Content-Type header."""
    try:
        status, headers, body = fetch_response(base_url + path, data)
    except (urllib.error.URLError, ConnectionError, TimeoutError) as error:
        # e.g. a redirect to an address that is not this site
        return f"no response: {error}"
    if isinstance(expect, tuple):
        expect, content_type = expect
        if not headers.get("content-type", "").startswith(content_type):
            return f"Content-Type {headers.get('content-type')!r}, not {content_type!r}: {body[:200]!r}"
    if isinstance(expect, int):
        return None if status == expect else f"HTTP {status}, not {expect}: {body[:200]!r}"
    if status != 200:
        return f"HTTP {status}: {body[:200]!r}"
    if callable(expect):
        try:
            return expect(body.decode(errors="replace"))
        except ValueError as error:
            return f"not the response expected ({error}): {body[:200]!r}"
    if expect in ("json", "found"):
        try:
            data = json.loads(body)
        except ValueError:
            return f"not JSON: {body[:200]!r}"
        if not data:
            return "empty JSON response"
        # an unknown star still returns JSON, with "status": "not-found"
        if expect == "found" and data[0].get("status") != "found":
            return f"star not found: {body[:200]!r}"
    elif expect == "png":
        if not body.startswith(b"\x89PNG"):
            return "not a PNG image"
    elif expect.encode() not in body:
        return f"{expect!r} not found in the page"
    return None


def wait_for_site(base_url: str, seconds: int) -> bool:
    """Wait until both the frontend and the API answer; they start at different speeds."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if all(fetch(base_url + path)[0] == 200 for path in ("/", "/hypatia/api/")):
                return True
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(5)
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Check a running HySite.")
    parser.add_argument("frontend", choices=["next", "web2py"], nargs="?", default="web2py",
                        help="which frontend the URL serves (web2py when left out)")
    parser.add_argument("base_url", help="for example http://localhost:8081 (web2py) or http://localhost:8083 (next)")
    parser.add_argument("--wait", type=int, default=300, help="seconds to wait for the site to start")
    args = parser.parse_args()
    base_url = args.base_url.rstrip("/")

    if not wait_for_site(base_url, args.wait):
        sys.exit(f"The site at {base_url} did not start within {args.wait} seconds")
    failures = 0
    pages = NEXT_CHECKS if args.frontend == "next" else WEB2PY_CHECKS
    checks = (pages + API_CHECKS + documentation_checks(args.frontend, base_url)
              + figure_settings_checks(args.frontend, base_url) + large_request_checks(args.frontend, base_url))
    for path, expect, *data in checks:
        if path == NEW_SESSION:
            new_session()
            continue
        start = time.monotonic()
        problem = check(base_url, path, expect, *data)
        label = f"POST {path} {str(data[0])[:60]}" if data else path
        print(f"{'FAIL' if problem else 'ok  '} {time.monotonic() - start:5.1f}s  {label}")
        if problem:
            print(f"       {problem}")
            failures += 1
    total = sum(path != NEW_SESSION for path, *_ in checks)
    print(f"\n{total - failures} of {total} checks passed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
