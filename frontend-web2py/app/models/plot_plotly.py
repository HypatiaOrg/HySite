"""
The plots: Plotly figures of what the API returns. The API decided the data, the target layers, the
histogram series, the density bins and the axes (api.web2py.plots, api.web2py.density); this only draws.
Each figure comes back as an HTML fragment holding the figure's data and layout; the page loads
static/js/plotly.min.js once (the copy bundled with the installed plotly package, see the Dockerfile).

Until October 2026 the scatter, targets and histogram plots were Bokeh figures (models/plot_bokeh.py).
Plotly draws them now, so the Next.js frontend (issue #19) can draw the same figures from the same data.
What the Bokeh plots did is kept: the hover text as a stacked column of every star under the cursor, the
z axis as a colour scale, the selected stars going to the star list, one legend entry per target layer
(click to hide), the normalized histogram, the "Hypatia Catalog" citation with the date, the figure size.
"""
import json
from datetime import datetime

import numpy as np
import plotly.graph_objects as go

PLOT_WIDTH = 750
PLOT_MARGIN_LEFT = 70   # the figures' left margin: the y axis line is here (the pages' controls line up with it)
PLOT_HEIGHT = 625
AXIS_FONT_SIZE = 16  # pixels: the 12pt of the Bokeh plots
# The data area of the Scatter, Target Lists and Density Map plots: one size and one place in the figure for
# all three, whatever is drawn around it (the histograms along the axes, the colour bar, the legend), so the
# three plots show the same view of the data and can be laid over each other (the owner's choice, 2026-12-06,
# answering question 1 of the issue #56 reply; the API decides the axis ranges by one rule for the same reason).
# The area is what the Scatter plot had in its 750 by 625 figure: 650 by 509 px, the y axis line at x = 70 and
# the top of the area 50 px down. The figure grows around it: a histogram strip of HISTOGRAM_STRIP px above and
# beside it, HISTOGRAM_GAP px off, and below it a colour bar or legend rows in the bottom margin
DATA_WIDTH = PLOT_WIDTH - PLOT_MARGIN_LEFT - 30
DATA_HEIGHT = 509
MARGIN_TOP, MARGIN_RIGHT, MARGIN_BOTTOM = 50, 30, 66   # the bottom one holds the tick labels and the axis title
HISTOGRAM_STRIP, HISTOGRAM_GAP = 130, 13
# the Scatter plot's colour bar (a z axis): room beside the plot in the right margin for the bar, COLORBAR_SIDE_GAP
# px off the plot, its tick labels and its title; the bar is as tall as the data area. Until 2026-12-06 the bar
# lay 0.4 of the plot tall at the plot's edge, and once the margins stopped growing for it (the one view of the
# data) its labels and title were cut off at the figure's edge
COLORBAR_SIDE, COLORBAR_SIDE_GAP, COLORBAR_THICKNESS = 105, 15, 20
LEGEND_ROW = 22   # px: one row of the Target Lists legend under the plot
LEGEND_PER_ROW = 5   # entries in a row of that legend


def figure_geometry(show_hist: bool, bottom_extra: int = 0, right_extra: int = 0) -> dict:
    """The figure's width, height and margins around the fixed data area, and the paper domains of the data
    axes and of the histograms' count axes: with show_hist the plot grows by a strip and a gap above and
    beside the data area; bottom_extra is room under the x axis title (the Density Map's colour bar, the
    Target Lists legend), right_extra room beside the plot (the Scatter plot's colour bar). Every figure of the
    three plots is laid out by this, so their data areas coincide."""
    extent_w = DATA_WIDTH + (HISTOGRAM_GAP + HISTOGRAM_STRIP if show_hist else 0)
    extent_h = DATA_HEIGHT + (HISTOGRAM_GAP + HISTOGRAM_STRIP if show_hist else 0)
    margin = dict(l=PLOT_MARGIN_LEFT, r=MARGIN_RIGHT + right_extra, t=MARGIN_TOP, b=MARGIN_BOTTOM + bottom_extra)
    return dict(
        width=PLOT_MARGIN_LEFT + extent_w + margin['r'], height=MARGIN_TOP + extent_h + margin['b'],
        margin=margin, extent=(extent_w, extent_h),
        points_x=[0, DATA_WIDTH / extent_w], points_y=[0, DATA_HEIGHT / extent_h],
        hist_x=[(DATA_WIDTH + HISTOGRAM_GAP) / extent_w, 1], hist_y=[(DATA_HEIGHT + HISTOGRAM_GAP) / extent_h, 1],
    )
# the Bokeh marker names of the catalog summary's target metadata, as Plotly symbols
MARKERS = {'circle': 'circle', 'square': 'square', 'diamond': 'diamond', 'triangle': 'triangle-up',
           'inverted_triangle': 'triangle-down', 'plus': 'cross', 'cross': 'cross', 'x': 'x', 'star': 'star',
           'asterisk': 'asterisk', 'square_pin': 'square', 'hex': 'hexagon', 'dot': 'circle', 'dash': 'line-ew'}
# a box or lasso selection sends the selected stars to the star list field, as the Bokeh plots did.
# The script runs after the figure's own script in the fragment; "text" holds the star names.
SELECT_SCRIPT = """
<script>
    (function() {
        var plot = document.getElementById("%(div_id)s");
        if (!plot || !plot.on) { return; }
        plot.on("plotly_selected", function(event) {
            if (!event) { return; }
            var names = event.points.filter(function(point) {
                return plot.data[point.curveNumber].type === "scattergl";  // not the histograms' bars
            }).map(function(point) {
                return (plot.data[point.curveNumber].text || [])[point.pointNumber];
            });
            $("#star_list").val(names.join(","));
            $("select[name='star_action']").val("only");
            $("select[name='star_source']").val("hip");
        });
    })();
</script>"""
# the hover labels: the stars within a few pixels of the cursor, stacked in columns that fill the window's
# height, as Bokeh's hover tool stacked them; the nearest 25, headed by "Showing 25 of N Stars" when there are more (Plotly's own hover shows one point per trace, and searches slowly over an SVG plot,
# so the figure has hovermode off and this script does the search over the traces' arrays instead)
HOVER_SCRIPT = """
<script>
    (function() {
        var plot = document.getElementById("%(div_id)s");
        if (!plot) { return; }
        var labels = %(labels)s, MAX_LABELS = 25, RADIUS = 4;  // pixels: a marker's radius (size 8)
        var types = {f8: Float64Array, f4: Float32Array, i4: Int32Array, i2: Int16Array, i1: Int8Array,
                     u4: Uint32Array, u2: Uint16Array, u1: Uint8Array};
        function values(column) {  // a plain list, or the base64 typed array Plotly's HTML holds
            if (Array.isArray(column)) { return column; }
            if (!column || !column.bdata) { return []; }
            var bytes = atob(column.bdata), buffer = new Uint8Array(bytes.length);
            for (var i = 0; i < bytes.length; i++) { buffer[i] = bytes.charCodeAt(i); }
            return new (types[column.dtype] || Float64Array)(buffer.buffer);
        }
        var cache = [];
        function columns(c) {  // the decoded arrays of a trace, decoded once
            var trace = plot.data[c];
            if (!cache[c] || cache[c].source !== trace.x) {
                cache[c] = {source: trace.x, x: values(trace.x), y: values(trace.y),
                            z: trace.customdata ? values(trace.customdata) : null, names: trace.text || []};
            }
            return cache[c];
        }
        var label = document.createElement("div");
        label.style.cssText = "position:absolute; display:none; pointer-events:none; z-index:1000;" +
            "background:rgba(255,255,255,0.95); border:1px solid #888; border-radius:3px; padding:2px 6px;" +
            "font-size:12px; font-weight:normal; text-align:left; white-space:nowrap; line-height:1.3; color:#222";
        document.body.appendChild(label);
        function hide() { label.style.display = "none"; }
        function show(event) {
            var layout = plot._fullLayout;
            if (!layout || !layout.xaxis || !layout.xaxis.d2p) { hide(); return; }
            var box = plot.getBoundingClientRect();
            // pixels from the top left of the points' axes (with the histograms shown, the axes take part of the figure)
            var xa = layout.xaxis, ya = layout.yaxis, found = [];
            var px = event.clientX - box.left - xa._offset, py = event.clientY - box.top - ya._offset;
            if (px < 0 || py < 0 || px > xa._length || py > ya._length) { hide(); return; }
            for (var c = 0; c < plot.data.length; c++) {
                if (plot.data[c].type !== "scattergl") { continue; }  // the histograms' bars are not stars
                if (plot._fullData[c] && plot._fullData[c].visible !== true) { continue; }  // hidden from the legend
                var data = columns(c);
                for (var i = 0; i < data.x.length; i++) {
                    var dx = xa.d2p(data.x[i]) - px, dy = ya.d2p(data.y[i]) - py, d = dx * dx + dy * dy;
                    if (d <= RADIUS * RADIUS) { found.push([d, c, i]); }
                }
            }
            if (!found.length) { hide(); return; }
            found.sort(function(a, b) { return a[0] - b[0]; });
            var items = [];
            if (found.length > MAX_LABELS) {
                items.push("<div style='padding:2px 0; color:#666'>Showing " + MAX_LABELS + " of " + found.length + " Stars</div>");
            }
            for (var k = 0; k < found.length && k < MAX_LABELS; k++) {
                var data = columns(found[k][1]), i = found[k][2];
                var text = labels.x + " = " + Number(data.x[i]).toFixed(2) + ", " + labels.y + " = " + Number(data.y[i]).toFixed(2);
                if (data.z && labels.z) { text += ", " + labels.z + " = " + Number(data.z[i]).toFixed(2); }
                items.push("<div style='padding:2px 0; border-top:1px solid #ddd'><b>" +
                           $("<span>").text(data.names[i] || "").html() + "</b><br/>" + $("<span>").text(text).html() + "</div>");
            }
            // the labels in columns: one column fills the height of the window, the next starts beside it
            function column(cells) { return "<div style='display:inline-block; vertical-align:top; padding:0 6px'>" + cells.join("") + "</div>"; }
            label.innerHTML = column(items.slice(0, 1));
            label.style.display = "block";
            var itemHeight = label.firstChild.firstChild.offsetHeight || 34;  // measured on the first item
            var perColumn = Math.max(1, Math.floor((window.innerHeight - 24) / itemHeight));
            var blocks = [];
            for (var start = 0; start < items.length; start += perColumn) { blocks.push(column(items.slice(start, start + perColumn))); }
            label.innerHTML = blocks.join("");
            // next to the cursor, kept inside the window
            var top = Math.min(event.pageY + 12, window.scrollY + window.innerHeight - label.offsetHeight - 4);
            var left = event.pageX + 12;
            if (event.clientX + 12 + label.offsetWidth > window.innerWidth) { left = Math.max(window.scrollX + 4, event.pageX - 12 - label.offsetWidth); }
            label.style.top = Math.max(window.scrollY + 4, top) + "px";
            label.style.left = left + "px";
        }
        var pending = null;
        plot.addEventListener("mousemove", function(event) {  // once per frame, not once per mouse event
            pending = event;
            window.requestAnimationFrame(function() { if (pending) { show(pending); pending = null; } });
        });
        plot.addEventListener("mouseleave", hide);
    })();
</script>"""


def plotted_axis(axis: dict | None, values: np.ndarray) -> tuple[list[float], str]:
    """The range and type of a data axis as the API decided them (api.web2py.plots.axis_range: "range" and
    "type" in the axes it returns). An older API answer without them gets the values' own span, so the plot
    still draws."""
    axis = axis or {}
    if axis.get('range') and axis.get('type'):
        return list(axis['range']), axis['type']
    return [float(np.min(values)), float(np.max(values))], 'linear'


def axis_style(label: str | None, do_gridlines: bool, **kwargs) -> dict:
    """What every axis gets: the label (underscores as spaces), the font size, the gridlines toggle. The margins
    are fixed (no automargin): the data area must not move for a wide tick label, so the three plots coincide."""
    return dict(title=dict(text=label.replace('_', ' ') if label else None, font=dict(size=AXIS_FONT_SIZE),
                           standoff=15),
                automargin=False, tickfont=dict(size=AXIS_FONT_SIZE), showgrid=do_gridlines, gridcolor='#e5e5e5',
                zeroline=False, showline=True, linecolor='black', ticks='outside', **kwargs)


# the toolbar: Plotly's "Zoom" is the drag-a-rectangle zoom, which the Bokeh toolbar called "Box Zoom", and visitors
# looked for that name (issue #35): a locale with that one entry, the other tooltips keep Plotly's text. No
# "Share chart..." button: it uploads the figure to Plotly's web service, which is not this site's business
PLOT_CONFIG = dict(locale='en-hypatia', locales={'en-hypatia': {'dictionary': {'Zoom': 'Box Zoom'}}},
                   modeBarButtonsToRemove=['sendChartToCloud'], showSendToCloud=False)


HISTOGRAM_OPACITY = 0.5   # the targets' histograms, one per list, drawn over each other


def plotly_bins(bins: dict | None, axis_type: str) -> dict | None:
    """An axis's bins as Plotly wants them, or None for Plotly's own bins: the API's bins are in data units,
    which a logarithmic axis cannot use."""
    if not bins or axis_type == 'log':
        return None
    return dict(start=bins['start'], end=bins['end'], size=bins['size'])


# the bin size boxes of a page and the axis whose bins each one sets (the API's bins, api.web2py.density, are
# named by axis; controllers/default.py bin_warnings)
BIN_BOXES_XY = [('xhist_bin_size', 'xaxis'), ('yhist_bin_size', 'yaxis')]
BIN_BOXES_HIST = [('hist_bin_size', 'xaxis')]


def log_bin_warnings(warnings: dict, axis_types: dict) -> dict:
    """
    plotly_bins gives a logarithmic axis Plotly's own bins whatever its bin size box says, so the box gets
    LOG_BINS_WARNING (the website's words, from the settings endpoint; models/summary.py) after any warning
    it has (controllers/default.py). axis_types is what the figure drew,
    by axis ('log' or 'linear', from axis_range: the API allowed the log and a value was positive), as
    create_plotly_scatter and create_plotly_targets return it. Like the API's warning on the bins, this one
    is made whether or not the histograms are shown: the page hides the box with them (plot_controls.html).
    """
    for box, axis in BIN_BOXES_XY:
        if axis_types.get(axis) == 'log':
            warnings[box] = f'{warnings[box]} {LOG_BINS_WARNING}' if box in warnings else LOG_BINS_WARNING
    return warnings


def add_marginal_histograms(fig: go.Figure, series: list[dict], bins: dict | None, x_type: str, y_type: str,
                            do_gridlines: bool, geometry: dict, opacity: float = 1.0) -> None:
    """The histograms along the x and y axes: one pair per series (x, y, color, name), over each other when
    there are several. The points' axes keep the data area (geometry, figure_geometry); the histograms' count
    axes take the strips above and beside it."""
    bins = bins or {}
    x_bins, y_bins = plotly_bins(bins.get('xaxis'), x_type), plotly_bins(bins.get('yaxis'), y_type)
    for one in series:
        marker = dict(color=one['color'], line=dict(color='black', width=1))
        common = dict(marker=marker, opacity=opacity, name=one['name'], legendgroup=one['name'],
                      showlegend=False, hoverinfo='skip')
        fig.add_trace(go.Histogram(x=one['x'], xbins=x_bins, yaxis='y2', **common))
        fig.add_trace(go.Histogram(y=one['y'], ybins=y_bins, xaxis='x2', **common))
    counts = dict(title=None, tickfont=dict(size=12), showgrid=do_gridlines, gridcolor='#e5e5e5', zeroline=False,
                  showline=True, linecolor='black', ticks='outside', fixedrange=True, automargin=False)
    # the points' axes drawn on all four sides (mirror), so the points and the histograms are framed apart
    fig.update_layout(barmode='overlay', bargap=0,
                      xaxis=dict(domain=geometry['points_x'], mirror=True),
                      yaxis=dict(domain=geometry['points_y'], mirror=True),
                      yaxis2=dict(domain=geometry['hist_y'], anchor='x', **counts),
                      xaxis2=dict(domain=geometry['hist_x'], anchor='y', **counts))


def plot_title(text: str) -> dict:
    """The title, over the left edge of the plot area: the toolbar lies along the top right (issue #35)."""
    return dict(text=text, xref='paper', x=0, xanchor='left')


def selection_title(star_count: int | None, planet_count: int | None) -> str:
    """The plot's title, "N stars selected" (or planets from stars); it is also the file name Plotly gives the
    saved image, which is why the Density Map needs one too (issue #56)."""
    if planet_count is not None:
        return f'{planet_count} planets selected from {star_count} stars'
    return f'{star_count} stars selected'


def citation(y_shift: int = 10) -> dict:
    """The "Hypatia Catalog <date>" note in the bottom left corner: y_shift pixels above the bottom of the plot
    area, or below it when negative (the Density Map puts it under its colour bar, since every part of its
    plot area is a coloured bin)."""
    return dict(text='Hypatia Catalog ' + datetime.now().strftime('%Y-%m-%d'), xref='paper', yref='paper',
                x=0, y=0, xanchor='left', yanchor='bottom', xshift=10, yshift=y_shift, showarrow=False, opacity=0.5)


def figure_html(fig: go.Figure, div_id: str, hover_labels: dict[str, str] | None = None,
                geometry: dict | None = None, **layout) -> str:
    """The figure as an HTML fragment (the page has plotly.min.js): the size and margins of its geometry
    (figure_geometry; the histogram page's figure has the plain 750 by 625 one), the white background, then any
    layout of the figure's own. With hover_labels (the axis labels for the hover text), the points plot gets
    the stacked hover labels and the selection into the star list."""
    geometry = geometry or figure_geometry(show_hist=False)
    # autoexpand off: Plotly would push the data area in to make room for a legend or a colour bar outside it,
    # and the area has to stay where the geometry put it; the geometry makes that room itself
    fig.update_layout(width=geometry['width'], height=geometry['height'], margin=dict(geometry['margin'], autoexpand=False),
                      paper_bgcolor='white', plot_bgcolor='white')
    if layout:
        fig.update_layout(**layout)
    if hover_labels:
        fig.update_layout(hovermode=False)
    html = fig.to_html(include_plotlyjs=False, full_html=False, div_id=div_id, config=PLOT_CONFIG)
    if hover_labels:
        labels = {axis[0]: label.replace('_', ' ') for axis, label in hover_labels.items()}
        html += SELECT_SCRIPT % dict(div_id=div_id)
        html += HOVER_SCRIPT % dict(div_id=div_id, labels=json.dumps(labels))
    return html


def create_plotly_scatter(name: list[str],
                          xaxis: list[float], yaxis: list[float], zaxis: list[float],
                          x_label: str = None, y_label: str = None, z_label: str = None,
                          star_count: int = None, planet_count: int = None,
                          do_xlog: bool = False, do_ylog: bool = False, do_zlog: bool = False,
                          xaxisinv: bool = False, yaxisinv: bool = False, zaxisinv: bool = False,
                          has_zaxis: bool = False, do_gridlines: bool = False,
                          bins: dict | None = None, show_hist: bool = False,
                          axes: dict | None = None,
                          ) -> tuple[str, dict]:
    """The scatter plot; with a z axis, the points are coloured on a Viridis scale with a colour bar beside
    the plot, as tall as the data area, in room the right margin makes for it (COLORBAR_SIDE). With show_hist,
    histograms of the points along each axis (bins from the API, api.web2py.density). The axes' ranges and
    types come from the API's axes (api.web2py.plots). Returns the figure's HTML and the axis types it drew
    ('log' or 'linear', by axis; log_bin_warnings)."""
    # if there is no data, then return a message
    if not xaxis:
        return 'No data points to display', {}
    xaxis = np.asarray(xaxis, dtype=float)
    yaxis = np.asarray(yaxis, dtype=float)
    axes = axes or {}
    labels = {'xaxis': x_label if x_label else 'X Axis', 'yaxis': y_label if y_label else 'Y Axis'}
    has_zaxis = bool(has_zaxis and len(zaxis))
    geometry = figure_geometry(show_hist, right_extra=COLORBAR_SIDE if has_zaxis else 0)
    marker = dict(size=8, color=HYPATIA_PURPLE, opacity=0.5, line=dict(color=HYPATIA_PURPLE, width=1))
    customdata = None
    if has_zaxis:
        zaxis = np.asarray(zaxis, dtype=float)
        labels['zaxis'] = z_label if z_label else 'Z Axis'
        customdata = zaxis
        # beside the plot (past the histogram strip when there is one), from the data area's bottom to its top
        # exactly: Plotly pads the bar's colours 10 px inside its length and offset unless told not to
        extent_w = geometry['extent'][0]
        colorbar = dict(title=dict(text=labels['zaxis'].replace('_', ' '), side='right'),
                        x=1 + COLORBAR_SIDE_GAP / extent_w, xanchor='left', y=0, yanchor='bottom',
                        len=geometry['points_y'][1], thickness=COLORBAR_THICKNESS, xpad=0, ypad=0,
                        outlinecolor='#cccccc', outlinewidth=1)
        # a log colour scale: the colours follow log10 of the value, the colour bar's ticks show the values
        if do_zlog and np.all(zaxis > 0):
            color = np.log10(zaxis)
            tick_powers = range(int(np.ceil(color.min())), int(np.floor(color.max())) + 1)
            colorbar.update(tickvals=list(tick_powers), ticktext=[f'{10.0 ** power:g}' for power in tick_powers])
        else:
            color = zaxis
        marker.update(color=color, colorscale='Viridis', reversescale=zaxisinv, showscale=True, colorbar=colorbar,
                      line=dict(width=0))
    # WebGL points: an SVG plot of ten thousand markers is slow to draw and to hover over
    fig = go.Figure(go.Scattergl(x=xaxis, y=yaxis, mode='markers', marker=marker, text=list(name),
                                 customdata=customdata, hoverinfo='skip', showlegend=False))
    # the axes' ranges and types as the API decided them, the same for the three plots of the selection
    x_range, x_type = plotted_axis(axes.get('xaxis'), xaxis)
    y_range, y_type = plotted_axis(axes.get('yaxis'), yaxis)
    fig.update_xaxes(range=x_range, type=x_type, **axis_style(labels['xaxis'], do_gridlines))
    fig.update_yaxes(range=y_range, type=y_type, **axis_style(labels['yaxis'], do_gridlines))
    if show_hist:
        add_marginal_histograms(fig, [dict(x=xaxis, y=yaxis, color=HYPATIA_PURPLE, name='Stars')], bins,
                                x_type, y_type, do_gridlines, geometry)
    fig.update_layout(title=plot_title(selection_title(star_count, planet_count)), annotations=[citation()])
    return (figure_html(fig, div_id='scatter-plot', hover_labels=labels, geometry=geometry),
            {'xaxis': x_type, 'yaxis': y_type})


def legend_under_plot(count: int, geometry: dict) -> tuple[dict, int]:
    """The Target Lists legend as rows under the x axis title, LEGEND_PER_ROW entries to a row, and the room
    (px) the rows take in the bottom margin. Until 2026-12-06 the legend lay inside the data area, over an
    extra margin of the y range; the three plots now share one range, so the legend left the area."""
    rows = -(-count // LEGEND_PER_ROW)
    extent_w, extent_h = geometry['extent']
    legend = dict(orientation='h', x=0, xanchor='left', y=-(MARGIN_BOTTOM + 4) / extent_h, yanchor='top',
                  entrywidth=extent_w / LEGEND_PER_ROW - 4, entrywidthmode='pixels', font=dict(size=12),
                  itemclick='toggle', itemdoubleclick='toggleothers')
    return legend, rows * LEGEND_ROW + 6


def create_plotly_targets(xaxis: list[float], yaxis: list[float],
                          layers: list[dict], number_of_targets: int,
                          x_label: str = None, y_label: str = None,
                          do_xlog: bool = False, do_ylog: bool = False,
                          xaxisinv: bool = False, yaxisinv: bool = False,
                          do_gridlines: bool = False,
                          bins: dict | None = None, show_hist: bool = False,
                          axes: dict | None = None,
                          ) -> tuple[str, dict]:
    """The targets plot: one scatter trace per layer the API made (api.web2py.plots.group_targets), with a
    legend entry each under the plot; a click on an entry hides its layer. With show_hist, a histogram of each
    layer along each axis, in the layer's colour, drawn over each other (bins from the API, shared by the
    layers). The axes' ranges and types come from the API's axes (api.web2py.plots), the same as the Scatter
    plot's for the selection. Returns the figure's HTML and the axis types it drew ('log' or 'linear', by
    axis; log_bin_warnings)."""
    if not layers:
        return 'No data points to display', {}
    xaxis = np.asarray(xaxis, dtype=float)
    yaxis = np.asarray(yaxis, dtype=float)
    axes = axes or {}
    labels = {'xaxis': x_label if x_label else 'X Axis', 'yaxis': y_label if y_label else 'Y Axis'}
    fig = go.Figure()
    for layer in layers:
        fig.add_trace(go.Scattergl(
            x=np.asarray(layer['x'], dtype=float), y=np.asarray(layer['y'], dtype=float), mode='markers',
            name=layer['label'], legendgroup=layer['label'],
            text=list(layer['names']), hoverinfo='skip',
            marker=dict(symbol=MARKERS.get(layer['marker'], 'circle'), size=8, color=layer['color'],
                        opacity=layer['fill_alpha'], line=dict(color=layer['color'], width=1)),
        ))
    x_range, x_type = plotted_axis(axes.get('xaxis'), xaxis)
    y_range, y_type = plotted_axis(axes.get('yaxis'), yaxis)
    fig.update_xaxes(range=x_range, type=x_type, **axis_style(labels['xaxis'], do_gridlines))
    fig.update_yaxes(range=y_range, type=y_type, **axis_style(labels['yaxis'], do_gridlines))
    # the legend's rows under the x axis title, in the bottom margin
    legend, legend_room = legend_under_plot(len(layers), figure_geometry(show_hist))
    geometry = figure_geometry(show_hist, bottom_extra=legend_room)
    if show_hist:
        add_marginal_histograms(fig, [dict(x=np.asarray(layer['x'], dtype=float), y=np.asarray(layer['y'], dtype=float),
                                           color=layer['color'], name=layer['label']) for layer in layers],
                                bins, x_type, y_type, do_gridlines, geometry, opacity=HISTOGRAM_OPACITY)
    fig.update_layout(
        title=plot_title(f'{number_of_targets} Targets selected'),
        legend=legend,
        annotations=[citation()],
    )
    return (figure_html(fig, div_id='targets-plot', hover_labels=labels, geometry=geometry),
            {'xaxis': x_type, 'yaxis': y_type})


def create_plotly_hist(series: list[dict], edges: list[float], x_range: list[float] | None,
                       x_label: str = None,
                       normalize: bool = False, xaxisinv: bool = False, do_gridlines: bool = False,
                       ) -> str:
    """The histogram: one bar series per entry the API made (api.web2py.plots.histogram_series), over the
    API's bin edges."""
    # if there is no data, then return a message
    if not x_range:
        return 'No data points to display'
    labels = {'xaxis': x_label if x_label else 'X Axis'}
    edges = np.asarray(edges, dtype=float)
    centres = (edges[:-1] + edges[1:]) / 2.0
    widths = np.diff(edges)
    max_hist_all = float(max(series[0]['counts']))
    # normalize if necessary
    if normalize:
        labels['yaxis'] = 'Relative Frequency'
        opacity = 0.5
    else:
        labels['yaxis'] = 'Number of Stellar Systems'
        opacity = 1.0
    fig = go.Figure()
    for one_series in series:
        fig.add_trace(go.Bar(
            x=centres, y=one_series['counts'], width=widths, name=one_series['label'], opacity=opacity,
            marker=dict(color=one_series['color'], line=dict(color='black', width=1)),
            customdata=np.column_stack([edges[:-1], edges[1:]]),
            hovertemplate=f"{labels['xaxis']} %{{customdata[0]:.2f}} to %{{customdata[1]:.2f}}<br>%{{y}}<extra>%{{fullData.name}}</extra>",
        ))
    # invert the plot if necessary
    x_range = list(x_range)
    if xaxisinv:
        x_range = x_range[::-1]
    fig.update_xaxes(range=x_range, **axis_style(labels['xaxis'], do_gridlines))
    fig.update_yaxes(range=[0, max_hist_all * 1.20], **axis_style(labels['yaxis'], do_gridlines))
    fig.update_layout(barmode='overlay', bargap=0, annotations=[citation()])
    return figure_html(fig, div_id='hist-plot')


def density_axis(axis_type: str, inverse: bool, gridcolor: str | None = None, linewidth: int | None = None) -> dict:
    """A density map axis: log or linear, reversed when inverted, gridlines in gridcolor (none without), and with
    linewidth a frame: a line on all four sides with the ticks outside."""
    style = dict(type=axis_type, autorange='reversed' if inverse else True, showgrid=gridcolor is not None, gridwidth=1)
    if gridcolor:
        style['gridcolor'] = gridcolor
    if linewidth:
        style.update(showline=True, linewidth=linewidth, linecolor='black', mirror=True, ticks='outside', ticklen=6,
                     tickwidth=1)
    return style


# the density map's bottom margin beyond the other plots': the colour bar, its title and, on a line of its own,
# the "Hypatia Catalog <date>" note; the bar's top sits COLORBAR_GAP px under the data area
DENSITY_BOTTOM = 94
COLORBAR_GAP = 56.55


def create_plotly_density(xaxis: list[float], yaxis: list[float],
                          x_bins: dict | None, y_bins: dict | None,
                          color_scale: list | str, histogram_color: str,
                          x_label: str = None, y_label: str = None,
                          do_xlog: bool = False, do_ylog: bool = False,
                          xaxisinv: bool = False, yaxisinv: bool = False,
                          do_gridlines: bool = False, show_xyhist: bool = True,
                          star_count: int = None, planet_count: int = None,
                          axes: dict | None = None, zero_color: str | None = None,
                          ) -> str:
    """The density map: a heat map of the points, with histograms along the axes when wanted. The API
    decided the points, the bins (start, end and size of each axis), the colours and the axes with their
    ranges (api.web2py.density, api.web2py.plots): the map takes the Scatter plot's data area and ranges, so
    the two lay over each other (2026-12-06). The plotted range reaches beyond the bins, and the map's area
    is filled under the bins with the colour of a bin with no stars (zero_color, the scale's first colour; the
    histograms' colour from an older API), with no gridlines over the map: the map fills the view without a
    border (the owner's choice, 2026-12-06). The histogram strips keep their tinted background. The colour scale starts at zero stars so that colour always means none. The title
    and the "Hypatia Catalog <date>" note are the other plots' (issue #56)."""
    # if there is no data, then return a message
    if not xaxis or not x_bins or not y_bins:
        return 'No data points to display'
    xaxis = np.asarray(xaxis, dtype=float)
    yaxis = np.asarray(yaxis, dtype=float)
    axes = axes or {}
    xbins = dict(start=x_bins['start'], end=x_bins['end'], size=x_bins['size'])
    ybins = dict(start=y_bins['start'], end=y_bins['end'], size=y_bins['size'])
    x_range, x_type = plotted_axis(axes.get('xaxis'), xaxis)
    y_range, y_type = plotted_axis(axes.get('yaxis'), yaxis)
    geometry = figure_geometry(show_xyhist, bottom_extra=DENSITY_BOTTOM)
    extent_w, extent_h = geometry['extent']
    # the colour bar lies under the data area, as wide as it and centred under it; its position is a fraction of
    # the plot's extent, which the histogram strips widen, so it is worked out from the pixels
    data_fraction = geometry['points_x'][1]
    colorbar = dict(title=dict(text='Number of stars per bin', side='bottom'), orientation='h',
                    x=data_fraction / 2, xanchor='center', len=data_fraction, y=-COLORBAR_GAP / extent_h,
                    yanchor='top', thickness=15, outlinecolor='#cccccc', outlinewidth=1)
    fig = go.Figure(go.Histogram2d(x=xaxis, y=yaxis, xbins=xbins, ybins=ybins, name='Density',
                                   colorscale=color_scale, colorbar=colorbar, showscale=True,
                                   zauto=False, zmin=0))
    # the map's whole area, under the bins, in the colour of no stars (a shape over the axes' domain: the plot
    # background would colour the histogram strips too)
    fig.add_shape(type='rect', xref='x domain', yref='y domain', x0=0, x1=1, y0=0, y1=1, layer='below',
                  fillcolor=zero_color or histogram_color, line=dict(width=0))
    # the data axes framed, with the API's range (not Plotly's, which would be the bins' edges), the title
    # 15 px off the tick labels and the margins fixed, as every plot's axes (axis_style)
    def data_axis(label, axis_type, inverse, plotted, **style):
        return dict(density_axis(axis_type, inverse, **style), autorange=False, range=plotted, zeroline=False,
                    title=dict(text=label, font=dict(size=AXIS_FONT_SIZE), standoff=15), automargin=False,
                    tickfont=dict(size=AXIS_FONT_SIZE), domain=None)
    if show_xyhist:
        # a histogram above the heat map on its x axis, one beside it on its y axis, in the strips of the
        # geometry; the histograms are named after the axis, the hover text being the bin's count alone
        histogram_marker = dict(color=histogram_color, line=dict(color="black", width=1))
        fig.add_trace(go.Histogram(x=xaxis, xbins=xbins, marker=histogram_marker, showlegend=False,
                                   name=x_label or 'X', hovertemplate='%{y}', yaxis='y2'))
        fig.add_trace(go.Histogram(y=yaxis, ybins=ybins, marker=histogram_marker, showlegend=False,
                                   name=y_label or 'Y', hovertemplate='%{x}', xaxis='x2'))
        # the heat map's axes framed, without gridlines; the histograms' count axes with the page's gridlines
        # toggle
        counts = dict(autorange=True, showgrid=do_gridlines, gridcolor='#e5e5e5', zeroline=False, automargin=False)
        fig.update_layout(
            xaxis=dict(data_axis(x_label, x_type, xaxisinv, x_range, linewidth=1), domain=geometry['points_x']),
            yaxis=dict(data_axis(y_label, y_type, yaxisinv, y_range, linewidth=1), domain=geometry['points_y']),
            yaxis2=dict(counts, domain=geometry['hist_y'], anchor='x'),
            xaxis2=dict(counts, domain=geometry['hist_x'], anchor='y'),
        )
    else:
        fig.update_layout(xaxis=data_axis(x_label, x_type, xaxisinv, x_range, linewidth=2),
                          yaxis=data_axis(y_label, y_type, yaxisinv, y_range, linewidth=2))
    # the figure's own layout over the shared one: a tinted plot area (seen in the histogram strips), the title,
    # and under the colour bar's title, on a line of its own, the "Hypatia Catalog <date>" note (on the heat map
    # it would sit on a bin; beside the colour bar's title it ran into it on a Mac's wider font, 2026-12-06)
    return figure_html(fig, div_id='density-plot', geometry=geometry, plot_bgcolor='#E5ECF6', bargap=0.05,
                       showlegend=False, title=plot_title(selection_title(star_count, planet_count)),
                       annotations=[citation(y_shift=-148)])
