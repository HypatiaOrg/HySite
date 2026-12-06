// The figures, as Plotly data and layout, from what the API returns. The API decided the data, the
// target layers, the histogram series and the axes with their ranges; this only draws, as models/plot_plotly.py.
import type {Config, Data, Layout, Shape} from "plotly.js";
import type {ScatterData, TargetsData, HistData, DensityData, AxesBins, Bins, AxisInfo} from "@/lib/plotTypes";

// the site's purple (the API's settings carry it too: colors.hypatia_purple)
export const HYPATIA_PURPLE = "#4e11b7";
export const PLOT_WIDTH = 750;
export const PLOT_HEIGHT = 625;
export const PLOT_MARGIN_LEFT = 70; // the y axis line is here; the controls under the plot start at the same edge
const AXIS_FONT_SIZE = 16; // pixels: the 12pt of the Bokeh plots
// The data area of the Scatter, Target Lists and Density Map plots: one size and one place in the figure for
// all three, whatever is drawn around it (the histograms along the axes, the colour bar, the legend), so the
// three plots show the same view of the data and can be laid over each other (the owner's choice, 2026-12-06,
// answering question 1 of the issue #56 reply; the API decides the axis ranges by one rule for the same reason).
// The area is what the Scatter plot had in its 750 by 625 figure: 650 by 509 px, the y axis line at x = 70 and
// the top of the area 50 px down. The figure grows around it: a histogram strip of HISTOGRAM_STRIP px above and
// beside it, HISTOGRAM_GAP px off, and below it a colour bar or legend rows in the bottom margin. The same
// numbers as the web2py figures' (models/plot_plotly.py), so the two sites draw alike
export const DATA_WIDTH = PLOT_WIDTH - PLOT_MARGIN_LEFT - 30;
export const DATA_HEIGHT = 509;
const MARGIN_TOP = 50,
    MARGIN_RIGHT = 30,
    MARGIN_BOTTOM = 66; // the bottom one holds the tick labels and the axis title
const HISTOGRAM_STRIP = 130,
    HISTOGRAM_GAP = 13;
// the Scatter plot's colour bar (a z axis): room beside the plot in the right margin for the bar, COLORBAR_SIDE_GAP
// px off the plot, its tick labels and its title; the bar is as tall as the data area. Until 2026-12-06 the bar
// lay 0.4 of the plot tall at the plot's edge, and once the margins stopped growing for it (the one view of the
// data) its labels and title were cut off at the figure's edge
export const COLORBAR_SIDE = 105;
const COLORBAR_SIDE_GAP = 15,
    COLORBAR_THICKNESS = 20;
const LEGEND_ROW = 22; // px: one row of the Target Lists legend under the plot
const LEGEND_PER_ROW = 5; // entries in a row of that legend
// the toolbar: Plotly's "Zoom" is the drag-a-rectangle zoom, which the Bokeh toolbar called "Box Zoom", and visitors
// looked for that name (issue #35); no "Share chart" button, which uploads the figure to Plotly's web service
export const PLOT_CONFIG: Partial<Config> = {
    locale: "en-hypatia",
    locales: {"en-hypatia": {dictionary: {Zoom: "Box Zoom"}}},
    modeBarButtonsToRemove: ["sendDataToCloud"],
    showSendToCloud: false,
};
const HISTOGRAM_OPACITY = 0.5; // the targets' histograms, one per list, drawn over each other
export type AxisType = "linear" | "log";
export type AxisTypes = {xaxis: AxisType; yaxis: AxisType};
// the Bokeh marker names of the catalog summary's target metadata, as Plotly symbols
const MARKERS: Record<string, string> = {
    circle: "circle",
    square: "square",
    diamond: "diamond",
    triangle: "triangle-up",
    inverted_triangle: "triangle-down",
    plus: "cross",
    cross: "cross",
    x: "x",
    star: "star",
    asterisk: "asterisk",
    square_pin: "square",
    hex: "hexagon",
    dot: "circle",
    dash: "line-ew",
};

// a figure: its traces and layout; the axis labels for the hover text of a points plot; and the axis types it
// drew (a histogram along a logarithmic axis uses Plotly's own bins, and the bin size box says so)
export type Figure = {
    data: Array<Data>;
    layout: Partial<Layout>;
    hoverLabels?: Record<string, string>;
    axisTypes?: AxisTypes;
};

// a trace from the API's arrays: Plotly's Data union is narrower than a trace built field by field, so this
// is the one cast
const trace = (spec: Record<string, unknown>): Data => spec as unknown as Data;

// the figure's width, height and margins around the fixed data area, and the paper domains of the data axes and
// of the histograms' count axes: with showHist the plot grows by a strip and a gap above and beside the data
// area; bottomExtra is room under the x axis title (the Density Map's colour bar, the Target Lists legend).
// Every figure of the three plots is laid out by this, so their data areas coincide
export type Geometry = {
    width: number;
    height: number;
    margin: {l: number; r: number; t: number; b: number};
    extent: [number, number];
    pointsX: [number, number];
    pointsY: [number, number];
    histX: [number, number];
    histY: [number, number];
};
export function figureGeometry(showHist: boolean, bottomExtra = 0, rightExtra = 0): Geometry {
    const grow = showHist ? HISTOGRAM_GAP + HISTOGRAM_STRIP : 0;
    const extentW = DATA_WIDTH + grow,
        extentH = DATA_HEIGHT + grow;
    const margin = {l: PLOT_MARGIN_LEFT, r: MARGIN_RIGHT + rightExtra, t: MARGIN_TOP, b: MARGIN_BOTTOM + bottomExtra};
    return {
        width: PLOT_MARGIN_LEFT + extentW + margin.r,
        height: MARGIN_TOP + extentH + margin.b,
        margin,
        extent: [extentW, extentH],
        pointsX: [0, DATA_WIDTH / extentW],
        pointsY: [0, DATA_HEIGHT / extentH],
        histX: [(DATA_WIDTH + HISTOGRAM_GAP) / extentW, 1],
        histY: [(DATA_HEIGHT + HISTOGRAM_GAP) / extentH, 1],
    };
}

// the range and type of a data axis as the API decided them (api.web2py.plots.axis_range: "range" and "type"
// in the axes it returns). An older API answer without them gets the values' own span, so the plot still draws
export function plottedAxis(
    axis: AxisInfo | undefined,
    values: Array<number>,
): {range: [number, number]; type: AxisType} {
    if (axis?.range && axis.type) return {range: [axis.range[0], axis.range[1]], type: axis.type};
    let low = Infinity,
        high = -Infinity;
    for (const value of values) {
        if (value < low) low = value;
        if (value > high) high = value;
    }
    if (!Number.isFinite(low)) {
        low = 0;
        high = 0;
    }
    return {range: [low, high], type: "linear"};
}

// what every axis gets: the label (underscores as spaces), the font size, the gridlines toggle, the title 15 px
// from the tick labels (what plotly.py's template gives the web2py figures). The margins are fixed (no
// automargin): the data area must not move for a wide tick label, so the three plots coincide
export function axisStyle(label: string | null, gridlines: boolean) {
    return {
        title: {
            text: label ? label.replace(/_/g, " ") : undefined,
            font: {size: AXIS_FONT_SIZE},
            standoff: 15,
        },
        automargin: false,
        tickfont: {size: AXIS_FONT_SIZE},
        showgrid: gridlines,
        gridcolor: "#e5e5e5",
        zeroline: false,
        showline: true,
        linecolor: "black",
        ticks: "outside" as const,
    };
}

// the title, over the left edge of the plot area: the toolbar lies along the top right (issue #35)
export function plotTitle(text: string) {
    return {text, xref: "paper" as const, x: 0, xanchor: "left" as const};
}

// an axis's bins as Plotly wants them, or undefined for Plotly's own bins: the API's bins are in data units,
// which a logarithmic axis cannot use
function plotlyBins(bins: Bins | undefined, axisType: AxisType) {
    if (!bins || axisType === "log") return undefined;
    return {start: bins.start, end: bins.end, size: bins.size};
}

// the count axis of a histogram strip along a plot's axis: no title, a smaller tick font, a black line with the
// ticks outside, the page's gridlines toggle, no zoom, and the margins fixed. The three plots' strips share it
// (the Density Map's strips drew no line or ticks until 2026-12-06, the owner's report)
export function countAxisStyle(gridlines: boolean) {
    return {
        title: undefined,
        tickfont: {size: 12},
        showgrid: gridlines,
        gridcolor: "#e5e5e5",
        zeroline: false,
        showline: true,
        linecolor: "black",
        ticks: "outside" as const,
        fixedrange: true,
        automargin: false,
    };
}

// the histograms along the x and y axes: one pair per series (x, y, color, name), over each other when there
// are several. The points' axes keep the data area (geometry); the histograms' count axes take the strips above
// and beside it
function addMarginalHistograms(
    traces: Array<Data>,
    layout: Partial<Layout>,
    series: Array<{x: Array<number>; y: Array<number>; color: string; name: string}>,
    bins: AxesBins | null | undefined,
    axisTypes: AxisTypes,
    gridlines: boolean,
    geometry: Geometry,
    opacity = 1.0,
) {
    const xbins = plotlyBins(bins?.xaxis, axisTypes.xaxis),
        ybins = plotlyBins(bins?.yaxis, axisTypes.yaxis);
    for (const one of series) {
        const common = {
            marker: {color: one.color, line: {color: "black", width: 1}},
            opacity,
            name: one.name,
            legendgroup: one.name,
            showlegend: false,
            hoverinfo: "skip",
        };
        traces.push(trace({type: "histogram", x: one.x, xbins, yaxis: "y2", ...common}));
        traces.push(trace({type: "histogram", y: one.y, ybins, xaxis: "x2", ...common}));
    }
    const counts = countAxisStyle(gridlines);
    // the points' axes drawn on all four sides (mirror), so the points and the histograms are framed apart
    Object.assign(layout, {
        barmode: "overlay",
        bargap: 0,
        xaxis: {...layout.xaxis, domain: geometry.pointsX, mirror: true},
        yaxis: {...layout.yaxis, domain: geometry.pointsY, mirror: true},
        yaxis2: {domain: geometry.histY, anchor: "x", ...counts},
        xaxis2: {domain: geometry.histX, anchor: "y", ...counts},
    });
}

// the Target Lists legend as rows under the x axis title, LEGEND_PER_ROW entries to a row, and the room (px) the
// rows take in the bottom margin. Until 2026-12-06 the legend lay inside the data area, over an extra margin of
// the y range; the three plots now share one range, so the legend left the area
export function legendUnderPlot(count: number, geometry: Geometry): {legend: Record<string, unknown>; room: number} {
    const rows = Math.ceil(count / LEGEND_PER_ROW);
    const [extentW, extentH] = geometry.extent;
    const legend = {
        orientation: "h",
        x: 0,
        xanchor: "left",
        y: -(MARGIN_BOTTOM + 4) / extentH,
        yanchor: "top",
        entrywidth: extentW / LEGEND_PER_ROW - 4,
        entrywidthmode: "pixels",
        font: {size: 12},
        itemclick: "toggle",
        itemdoubleclick: "toggleothers",
    };
    return {legend, room: rows * LEGEND_ROW + 6};
}

// the plot's title, "N stars selected" (or planets from stars); it is also the file name Plotly gives the saved
// image, which is why the density map needs one too (issue #56)
export function selectionTitle(starCount: number | null, planetCount: number | null) {
    if (planetCount !== null && planetCount !== undefined)
        return `${planetCount} planets selected from ${starCount} stars`;
    return `${starCount} stars selected`;
}

// the "Hypatia Catalog <date>" note in the bottom left corner: yshift pixels above the bottom of the plot
// area, or below it when negative (the density map puts it under its colour bar, since every part of its
// plot area is a coloured bin)
export function citation(yshift = 10) {
    const date = new Date().toISOString().slice(0, 10);
    return {
        text: "Hypatia Catalog " + date,
        xref: "paper" as const,
        yref: "paper" as const,
        x: 0,
        y: 0,
        xanchor: "left" as const,
        yanchor: "bottom" as const,
        xshift: 10,
        yshift,
        showarrow: false,
        opacity: 0.5,
    };
}

// the size and margins of a geometry (the histogram page's figure has the plain 750 by 625 one), the white
// background. autoexpand off: Plotly would push the data area in to make room for a legend or a colour bar
// outside it, and the area has to stay where the geometry put it; the geometry makes that room itself
const baseLayout = (geometry: Geometry = figureGeometry(false)): Partial<Layout> => ({
    width: geometry.width,
    height: geometry.height,
    paper_bgcolor: "white",
    plot_bgcolor: "white",
    // (autoexpand is not in the 3.x type definitions, the newest published; plotly.js 4 knows it)
    margin: {...geometry.margin, autoexpand: false} as Layout["margin"],
});

// what the scatter and targets figures may add: the histograms along the axes, and the site's purple
export type FigureOptions = {showHist?: boolean; purple?: string};

// the scatter plot; with a z axis, the points are coloured on a Viridis scale with a colour bar. With showHist,
// histograms of the points along each axis (bins from the API, api.web2py.density). The axes' ranges and types
// come from the API's axes (api.web2py.plots), the same for the three plots of the selection
// whether the scatter data colours its points: a z axis with values (the figure is then wider by COLORBAR_SIDE)
export function hasColorAxis(data: ScatterData): boolean {
    return Boolean(data.axes?.zaxis) && (data.outputs?.zaxis?.length ?? 0) > 0;
}

export function scatterFigure(data: ScatterData, gridlines: boolean, options: FigureOptions = {}): Figure | null {
    const x = data.outputs.xaxis ?? [],
        y = data.outputs.yaxis ?? [],
        names = data.outputs.name ?? [];
    if (!x.length) return null;
    const purple = options.purple ?? HYPATIA_PURPLE;
    const axes = data.axes;
    const labels: Record<string, string> = {x: axes.xaxis.label || "X Axis", y: axes.yaxis.label || "Y Axis"};
    const z = data.outputs.zaxis ?? [];
    const hasZ = hasColorAxis(data);
    const showHist = Boolean(options.showHist);
    const geometry = figureGeometry(showHist, 0, hasZ ? COLORBAR_SIDE : 0);
    const marker: Record<string, unknown> = {
        size: 8,
        color: purple,
        opacity: 0.5,
        line: {color: purple, width: 1},
    };
    let customdata: Array<number> | undefined;
    if (hasZ && axes.zaxis) {
        labels.z = axes.zaxis.label || "Z Axis";
        customdata = z;
        // beside the plot (past the histogram strip when there is one), from the data area's bottom to its top
        // exactly: Plotly pads the bar's colours 10 px inside its length and offset unless told not to
        const colorbar: Record<string, unknown> = {
            title: {text: labels.z.replace(/_/g, " "), side: "right"},
            x: 1 + COLORBAR_SIDE_GAP / geometry.extent[0],
            xanchor: "left",
            y: 0,
            yanchor: "bottom",
            len: geometry.pointsY[1],
            thickness: COLORBAR_THICKNESS,
            xpad: 0,
            ypad: 0,
            outlinecolor: "#cccccc",
            outlinewidth: 1,
        };
        let color: Array<number> = z;
        // a log colour scale: the colours follow log10 of the value, the colour bar's ticks show the values
        if (axes.zaxis.log && z.every((value) => value > 0)) {
            color = z.map((value) => Math.log10(value));
            const powers: Array<number> = [];
            for (let power = Math.ceil(Math.min(...color)); power <= Math.floor(Math.max(...color)); power++)
                powers.push(power);
            colorbar.tickvals = powers;
            colorbar.ticktext = powers.map((power) => String(10 ** power));
        }
        Object.assign(marker, {
            color,
            colorscale: "Viridis",
            reversescale: axes.zaxis.inverse,
            showscale: true,
            colorbar,
            line: {width: 0},
        });
    }
    // WebGL points: an SVG plot of ten thousand markers is slow to draw and to hover over
    const points = trace({
        type: "scattergl",
        x,
        y,
        mode: "markers",
        marker,
        text: names,
        customdata,
        hoverinfo: "skip",
        showlegend: false,
    });
    const xr = plottedAxis(axes.xaxis, x),
        yr = plottedAxis(axes.yaxis, y);
    const layout: Partial<Layout> = {
        ...baseLayout(geometry),
        hovermode: false,
        xaxis: {range: xr.range, type: xr.type, ...axisStyle(labels.x, gridlines)},
        yaxis: {range: yr.range, type: yr.type, ...axisStyle(labels.y, gridlines)},
        title: plotTitle(selectionTitle(data.star_count, data.planet_count)),
        annotations: [citation()],
    };
    const traces = [points];
    const axisTypes: AxisTypes = {xaxis: xr.type, yaxis: yr.type};
    if (showHist)
        addMarginalHistograms(
            traces,
            layout,
            [{x, y, color: purple, name: "Stars"}],
            data.bins,
            axisTypes,
            gridlines,
            geometry,
        );
    return {data: traces, layout, hoverLabels: labels, axisTypes};
}

// the targets plot: one trace per layer the API made, with a legend entry each under the plot; a click on an
// entry hides its layer. With showHist, a histogram of each layer along each axis, in the layer's colour, drawn
// over each other (bins from the API, shared by the layers). The axes' ranges and types come from the API's
// axes, the same as the scatter plot's for the selection
export function targetsFigure(data: TargetsData, gridlines: boolean, options: FigureOptions = {}): Figure | null {
    if (!data.layers?.length) return null;
    const showHist = Boolean(options.showHist);
    const axes = data.axes;
    const labels: Record<string, string> = {x: axes.xaxis.label || "X Axis", y: axes.yaxis.label || "Y Axis"};
    const traces = data.layers.map((layer) =>
        trace({
            type: "scattergl",
            x: layer.x,
            y: layer.y,
            mode: "markers",
            name: layer.label,
            legendgroup: layer.label,
            text: layer.names,
            hoverinfo: "skip",
            marker: {
                symbol: MARKERS[layer.marker] ?? "circle",
                size: 8,
                color: layer.color,
                opacity: layer.fill_alpha,
                line: {color: layer.color, width: 1},
            },
        }),
    );
    const x = data.outputs.xaxis ?? [],
        y = data.outputs.yaxis ?? [];
    const xr = plottedAxis(axes.xaxis, x),
        yr = plottedAxis(axes.yaxis, y);
    // the legend's rows under the x axis title, in the bottom margin
    const {legend, room} = legendUnderPlot(data.layers.length, figureGeometry(showHist));
    const geometry = figureGeometry(showHist, room);
    const layout: Partial<Layout> = {
        ...baseLayout(geometry),
        hovermode: false,
        xaxis: {range: xr.range, type: xr.type, ...axisStyle(labels.x, gridlines)},
        yaxis: {range: yr.range, type: yr.type, ...axisStyle(labels.y, gridlines)},
        title: plotTitle(`${data.number_of_targets} Targets selected`),
        legend: legend as Layout["legend"],
        annotations: [citation()],
    };
    const axisTypes: AxisTypes = {xaxis: xr.type, yaxis: yr.type};
    if (showHist)
        addMarginalHistograms(
            traces,
            layout,
            data.layers.map((layer) => ({x: layer.x, y: layer.y, color: layer.color, name: layer.label})),
            data.bins,
            axisTypes,
            gridlines,
            geometry,
            HISTOGRAM_OPACITY,
        );
    return {data: traces, layout, hoverLabels: labels, axisTypes};
}

// the histogram: one bar series per entry the API made, over the API's bin edges
export function histFigure(data: HistData, normalize: boolean, inverse: boolean, gridlines: boolean): Figure | null {
    if (!data.x_range || !data.series?.length) return null;
    const edges = data.edges;
    const centres = edges.slice(0, -1).map((edge, index) => (edge + edges[index + 1]) / 2);
    const widths = edges.slice(0, -1).map((edge, index) => edges[index + 1] - edge);
    const xLabel = data.labels.xaxis || "X Axis";
    const yLabel = normalize ? "Relative Frequency" : "Number of Stellar Systems";
    const opacity = normalize ? 0.5 : 1.0;
    const maxAll = Math.max(...data.series[0].counts);
    const traces = data.series.map((series) =>
        trace({
            type: "bar",
            x: centres,
            y: series.counts,
            width: widths,
            name: series.label,
            opacity,
            marker: {color: series.color, line: {color: "black", width: 1}},
            customdata: edges.slice(0, -1).map((edge, index) => [edge, edges[index + 1]]),
            hovertemplate: `${xLabel} %{customdata[0]:.2f} to %{customdata[1]:.2f}<br>%{y}<extra>%{fullData.name}</extra>`,
        }),
    );
    const range = inverse ? [data.x_range[1], data.x_range[0]] : [data.x_range[0], data.x_range[1]];
    const layout: Partial<Layout> = {
        ...baseLayout(),
        xaxis: {range, ...axisStyle(xLabel, gridlines)},
        yaxis: {range: [0, maxAll * 1.2], ...axisStyle(yLabel, gridlines)},
        barmode: "overlay",
        bargap: 0,
        annotations: [citation()],
    };
    return {data: traces, layout};
}

// the density map's bottom margin beyond the other plots': the colour bar, its title and, on a line of its own,
// the "Hypatia Catalog <date>" note; the bar's top sits COLORBAR_GAP px under the data area
const DENSITY_BOTTOM = 94;
const COLORBAR_GAP = 56.55;

// the density map: a heat map of the points, with histograms along the axes when wanted. The API decided the
// points, the bins (start, end and size of each axis), the colours and the axes with their ranges
// (api.web2py.density, api.web2py.plots): the map takes the scatter plot's data area and ranges, so the two lay
// over each other (2026-12-06). With scale, the fraction of the full size the page draws the figure at (a narrow
// window): Plotly places the colour bar by a fraction of the plot's height, which shrinks with the figure while
// the margins, the fonts and the gap the bar needs do not, so the fraction is worked out for the plot the page
// will have
export function densityFigure(data: DensityData, gridlines: boolean, scale = 1): Figure | null {
    const x = data.outputs.xaxis ?? [],
        y = data.outputs.yaxis ?? [];
    if (!x.length || !data.bins) return null;
    const axes = data.axes;
    const xbins = {start: data.bins.xaxis.start, end: data.bins.xaxis.end, size: data.bins.xaxis.size};
    const ybins = {start: data.bins.yaxis.start, end: data.bins.yaxis.end, size: data.bins.yaxis.size};
    const histogramMarker = {color: data.histogram_color, line: {color: "black", width: 1}};
    const xr = plottedAxis(axes.xaxis, x),
        yr = plottedAxis(axes.yaxis, y);
    const geometry = figureGeometry(data.show_xyhist, DENSITY_BOTTOM);
    const extentH = Math.round(geometry.height * scale) - geometry.margin.t - geometry.margin.b;
    // the colour bar lies under the data area, as wide as it and centred under it; its position is a fraction of
    // the plot's extent, which the histogram strips widen, so it is worked out from the pixels
    const dataFraction = geometry.pointsX[1];
    const heatmap: Record<string, unknown> = {
        type: "histogram2d",
        x,
        y,
        xbins,
        ybins,
        name: "Density",
        colorscale: data.color_scale,
        colorbar: {
            title: {text: "Number of stars per bin", side: "bottom"},
            orientation: "h",
            x: dataFraction / 2,
            xanchor: "center",
            len: dataFraction,
            y: -COLORBAR_GAP / extentH,
            yanchor: "top",
            thickness: 15,
            outlinecolor: "#cccccc",
            outlinewidth: 1,
        },
        showscale: true,
        // the scale starts at zero stars, so its first colour always means none
        zauto: false,
        zmin: 0,
    };
    // the data axes as every plot's axes (axisStyle: the same ticks, line, fonts and fixed margins, so the tick
    // labels of the three plots lie on the same pixels; the map's own tick length and 2 px frame moved them by 1
    // to 2 px, 2026-12-06), framed on all four sides, without gridlines (none over the map, the owner's choice,
    // 2026-12-06), with the API's range (not Plotly's, which would be the bins' edges; reversed by the API when
    // inverted)
    const dataAxis = (label: string, plotted: {range: [number, number]; type: AxisType}) => ({
        ...axisStyle(label, false),
        type: plotted.type,
        autorange: false,
        range: plotted.range,
        mirror: true,
    });
    // the figure's own layout over the shared one (the white plot area of every plot, seen in the histogram
    // strips: their grey tint went, to match the other plots, the owner's choice, 2026-12-06); under the bins,
    // over the map's whole area, the colour of a bin with no stars, so the map fills the view without a border
    // where the plotted range reaches beyond the bins (the owner's choice, 2026-12-06; a shape, since the plot
    // background would colour the histogram strips too); the title; and under the colour bar's title,
    // on a line of its own, the "Hypatia Catalog <date>" note (on the heat map it would sit on a bin; beside the
    // colour bar's title it ran into it on a Mac's wider font, 2026-12-06). The title is the scatter plot's, and
    // names the saved image (issue #56)
    const layout: Partial<Layout> = {
        ...baseLayout(geometry),
        shapes: [
            {
                type: "rect",
                xref: "x domain",
                yref: "y domain",
                x0: 0,
                x1: 1,
                y0: 0,
                y1: 1,
                layer: "below",
                fillcolor: data.zero_color ?? data.histogram_color,
                line: {width: 0},
            } as Shape,
        ],
        bargap: 0.05,
        showlegend: false,
        title: plotTitle(selectionTitle(data.star_count, data.planet_count)),
        annotations: [citation(-148)],
    };
    if (data.show_xyhist) {
        // a histogram above the heat map on its x axis, one beside it on its y axis, in the strips of the
        // geometry; the histograms are named after the axis, the hover text being the bin's count alone
        const top = trace({
            type: "histogram",
            x,
            xbins,
            marker: histogramMarker,
            showlegend: false,
            name: axes.xaxis.label || "X",
            hovertemplate: "%{y}",
            xaxis: "x",
            yaxis: "y2",
        });
        const side = trace({
            type: "histogram",
            y,
            ybins,
            marker: histogramMarker,
            showlegend: false,
            name: axes.yaxis.label || "Y",
            hovertemplate: "%{x}",
            xaxis: "x2",
            yaxis: "y",
        });
        Object.assign(heatmap, {xaxis: "x", yaxis: "y"});
        // the heat map's axes in the strips' geometry; the histograms' count axes as the other plots' strips
        const counts = {...countAxisStyle(gridlines), autorange: true};
        Object.assign(layout, {
            xaxis: {...dataAxis(axes.xaxis.label, xr), domain: geometry.pointsX},
            yaxis: {...dataAxis(axes.yaxis.label, yr), domain: geometry.pointsY},
            yaxis2: {...counts, domain: geometry.histY, anchor: "x"},
            xaxis2: {...counts, domain: geometry.histX, anchor: "y"},
        });
        return {data: [top, side, trace(heatmap)], layout};
    }
    Object.assign(layout, {
        xaxis: dataAxis(axes.xaxis.label, xr),
        yaxis: dataAxis(axes.yaxis.label, yr),
    });
    return {data: [trace(heatmap)], layout};
}
