// What the hover labels and the selection need from a drawn Plotly figure. Plotly keeps the drawn axes
// (data to pixel) and the traces' arrays on the element without types; the casts are here and nowhere else.
import type {PlotlyHTMLElement} from "plotly.js";

// a drawn axis: a value to a pixel from the axis's start, and where the axis lies in the figure (the points'
// axes take part of the figure when the histogram strips are shown)
type DrawnAxis = {d2p: (value: number) => number; _offset: number; _length: number};
export type Trace = {
    type?: string;
    x?: ArrayLike<number>;
    y?: ArrayLike<number>;
    customdata?: ArrayLike<number>;
    text?: Array<string>;
};
type Drawn = {
    _fullLayout?: {xaxis?: DrawnAxis; yaxis?: DrawnAxis};
    _fullData?: Array<{visible: boolean | string}>;
    data: Array<Trace>;
};

const drawn = (plot: PlotlyHTMLElement) => plot as unknown as HTMLElement & Drawn;

// the points' area on the page, with the axes that turn a value into a pixel; null until the figure is drawn.
// The area is the points' axes' own (their offset and length), not the figure's whole plot area, which the
// histogram strips share: measured from the whole area, the labels looked for the points 143 px above them
// with the strips shown (2026-12-07)
export function plotArea(
    plot: PlotlyHTMLElement,
): {left: number; top: number; width: number; height: number; xaxis: DrawnAxis; yaxis: DrawnAxis} | null {
    const layout = drawn(plot)._fullLayout;
    if (!layout?.xaxis?.d2p || !layout.yaxis?.d2p) return null;
    const box = plot.getBoundingClientRect();
    return {
        left: box.left + layout.xaxis._offset,
        top: box.top + layout.yaxis._offset,
        width: layout.xaxis._length,
        height: layout.yaxis._length,
        xaxis: layout.xaxis,
        yaxis: layout.yaxis,
    };
}

// the traces' arrays, as given to Plotly
export const traces = (plot: PlotlyHTMLElement): Array<Trace> => drawn(plot).data;

// the stars' traces, with their x and y: not the histogram strips' bars, which have one of the two only
export const isPoints = (trace: Trace): trace is Trace & {x: ArrayLike<number>; y: ArrayLike<number>} =>
    trace.type === "scattergl" && Boolean(trace.x) && Boolean(trace.y);

// false for a layer hidden from the legend
export const traceVisible = (plot: PlotlyHTMLElement, curve: number): boolean =>
    drawn(plot)._fullData?.[curve] ? drawn(plot)._fullData![curve].visible === true : true;

// the star's name behind a point
export const pointName = (plot: PlotlyHTMLElement, curve: number, point: number): string | undefined =>
    drawn(plot).data[curve]?.text?.[point];
