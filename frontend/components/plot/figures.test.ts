import {describe, expect, test} from "vitest";
import {
    densityFigure,
    histFigure,
    scatterFigure,
    targetsFigure,
    plottedAxis,
    figureGeometry,
    setFigureSettings,
    hasColorAxis,
    countAxisStyle,
    type Figure,
} from "@/components/plot/figures";
import type {DensityData, TargetsData} from "@/lib/plotTypes";
import {testFigureSettings as F} from "@/lib/figureSettings.testdata";

// the figures are drawn with the settings the API serves; the tests hand over a sample of them
setFigureSettings(F);
const DATA_WIDTH = F.plot_width - F.plot_margin_left - F.margin_right,
    DATA_HEIGHT = F.data_height,
    PLOT_MARGIN_LEFT = F.plot_margin_left,
    COLORBAR_SIDE = F.colorbar_side;

describe("a plotted axis", () => {
    test("takes the range and type the API decided", () => {
        expect(plottedAxis({label: "x", log: true, inverse: false, range: [0, 2], type: "log"}, [1, 100])).toEqual({
            range: [0, 2],
            type: "log",
        });
    });
    test("without them (an older API), the values' own span, linear", () => {
        expect(plottedAxis({label: "x", log: false, inverse: false}, [3, 1, 2])).toEqual({
            range: [1, 3],
            type: "linear",
        });
        expect(plottedAxis(undefined, []).range).toEqual([0, 0]);
    });
});

// where a figure's data area lies, in pixels from the figure's top left corner, and its size: the margins, the
// plot's extent and the data axes' domains
function dataArea(figure: Figure) {
    const {width = 0, height = 0, margin} = figure.layout;
    const m = margin as {l: number; r: number; t: number; b: number};
    const xd = (figure.layout.xaxis?.domain as [number, number] | undefined) ?? [0, 1];
    const yd = (figure.layout.yaxis?.domain as [number, number] | undefined) ?? [0, 1];
    const extentW = width - m.l - m.r,
        extentH = height - m.t - m.b;
    return {
        left: m.l,
        top: m.t + Math.round(extentH * (1 - yd[1])),
        w: Math.round(extentW * (xd[1] - xd[0])),
        h: Math.round(extentH * (yd[1] - yd[0])),
    };
}

describe("the one view of the data (2026-12-06)", () => {
    const axes = {
        xaxis: {
            label: "[Fe/H]",
            log: false,
            inverse: false,
            range: [-1, 3] as [number, number],
            type: "linear" as const,
        },
        yaxis: {
            label: "[Si/H]",
            log: false,
            inverse: false,
            range: [0, 5] as [number, number],
            type: "linear" as const,
        },
    };
    const scatter = {
        outputs: {name: ["a", "b", "c"], xaxis: [0, 1, 2], yaxis: [1, 2, 3]},
        labels: {},
        axes,
        star_count: 3,
        planet_count: null,
        is_loggable: {},
        bins: {
            xaxis: {start: 0, end: 2, size: 1, mode: "std dev"},
            yaxis: {start: 1, end: 3, size: 1, mode: "std dev"},
        },
    };
    const targets: TargetsData = {
        ...scatter,
        layers: [
            {
                group: "a",
                label: "A",
                color: "red",
                fill_alpha: 0.5,
                line_alpha: 0.5,
                marker: "circle",
                x: [0],
                y: [1],
                names: ["a"],
                handles: [[]],
            },
            {
                group: "b",
                label: "B",
                color: "blue",
                fill_alpha: 0.5,
                line_alpha: 0.5,
                marker: "square",
                x: [1, 2],
                y: [2, 3],
                names: ["b", "c"],
                handles: [[], []],
            },
        ],
        number_of_targets: 3,
    };
    const density: DensityData = {
        ...scatter,
        show_xyhist: true,
        color_palette: "HyPurple",
        color_scale: "Viridis",
        histogram_color: "#4e11b7",
        bin_tags: [],
    };
    const coloured = {
        ...scatter,
        outputs: {...scatter.outputs, zaxis: [5000, 5500, 6000]},
        axes: {...axes, zaxis: {label: "Effective Temperature", log: false, inverse: false}},
    };
    const figures = {
        scatter: scatterFigure(scatter, false)!,
        "scatter with histograms": scatterFigure(scatter, false, {showHist: true})!,
        "scatter with a colour axis": scatterFigure(coloured, false)!,
        "scatter with a colour axis and histograms": scatterFigure(coloured, false, {showHist: true})!,
        targets: targetsFigure(targets, false)!,
        "targets with histograms": targetsFigure(targets, false, {showHist: true})!,
        density: densityFigure({...density, show_xyhist: false}, false)!,
        "density with histograms": densityFigure(density, false)!,
    };
    test("the data area is 650 by 509 px at the same place in every figure without histograms", () => {
        for (const figure of Object.values(figures)) {
            if (figure.layout.xaxis?.domain) continue;
            expect(dataArea(figure)).toEqual({left: PLOT_MARGIN_LEFT, top: 50, w: DATA_WIDTH, h: DATA_HEIGHT});
        }
        expect(figureGeometry(false).width).toBe(750);
        expect(figureGeometry(false).height).toBe(625);
    });
    test("the histograms shrink the data area inside the same figure, keeping its shape (2026-12-13)", () => {
        // the figure is the size it is without the histograms, so the settings form beside it does not move
        for (const [plain, withHistograms] of [
            ["scatter", "scatter with histograms"],
            ["scatter with a colour axis", "scatter with a colour axis and histograms"],
            ["targets", "targets with histograms"],
            ["density", "density with histograms"],
        ] as Array<[keyof typeof figures, keyof typeof figures]>) {
            expect(figures[withHistograms].layout.width).toBe(figures[plain].layout.width);
            expect(figures[withHistograms].layout.height).toBe(figures[plain].layout.height);
            // a strip of 130 px and a gap of 13 above the area: 509 - 143 = 366 px tall, and as wide as its
            // shape makes it, 366 * 650 / 509
            const area = dataArea(figures[withHistograms]);
            expect(area).toEqual({left: PLOT_MARGIN_LEFT, top: 50 + 143, w: 467, h: 366});
            const [xd, yd] = [figures[withHistograms].layout.xaxis!.domain!, figures[withHistograms].layout.yaxis!.domain!];
            const m = figures[withHistograms].layout.margin as {l: number; r: number; t: number; b: number};
            const extentW = figures[withHistograms].layout.width! - m.l - m.r,
                extentH = figures[withHistograms].layout.height! - m.t - m.b;
            expect((extentW * xd[1]) / (extentH * yd[1])).toBeCloseTo(DATA_WIDTH / DATA_HEIGHT);
        }
        // the strip beside the area ends 15 px from the figure's edge (histogram_margin_right), nearer than the 30 of a plain figure
        const geometry = figureGeometry(true);
        expect(geometry.margin.r).toBe(15);
        expect(geometry.width).toBe(750);
        expect(geometry.histX[1]).toBe(1);
        expect(geometry.histY[1]).toBe(1);
    });
    test("a colour axis puts its bar beside the plot, as tall as the data area, in a wider right margin (2026-12-06)", () => {
        expect(hasColorAxis(scatter)).toBe(false);
        expect(hasColorAxis(coloured)).toBe(true);
        // the figure is 750 px and the bar's room wide, histograms or not; with them the plot's extent reaches
        // 15 px further right and the data area, and so the bar, is 366 px tall
        for (const [showHist, extentW, dataH] of [
            [false, 650, 509],
            [true, 665, 366],
        ] as Array<[boolean, number, number]>) {
            const figure = scatterFigure(coloured, false, {showHist})!;
            expect(figure.layout.width).toBe(750 + COLORBAR_SIDE);
            const bar = (figure.data[0] as {marker: {colorbar: Record<string, unknown>}}).marker.colorbar;
            expect(bar.title).toEqual({text: "Effective Temperature", side: "right"});
            expect(bar.x).toBeCloseTo(1 + 15 / extentW);
            expect(bar.y).toBe(0);
            expect(bar.len).toBeCloseTo(dataH / 509);
            expect(bar.thickness).toBe(20);
            expect([bar.xpad, bar.ypad]).toEqual([0, 0]);
        }
    });
    test("every figure draws the ranges the API decided", () => {
        for (const figure of Object.values(figures)) {
            expect(figure.layout.xaxis?.range).toEqual([-1, 3]);
            expect(figure.layout.yaxis?.range).toEqual([0, 5]);
        }
    });
    test("the targets legend lies under the plot, in the bottom margin, and the margins never auto-expand", () => {
        const figure = figures.targets;
        const legend = figure.layout.legend as {y: number; yanchor: string};
        expect(legend.yanchor).toBe("top");
        expect(legend.y).toBeLessThan(0);
        expect((figure.layout.margin as {b: number}).b).toBeGreaterThan(66);
        for (const other of Object.values(figures))
            expect((other.layout.margin as {autoexpand: boolean}).autoexpand).toBe(false);
    });
});

describe("the histogram figure", () => {
    const data = {
        labels: {xaxis: "[Fe/H]", yaxis: "Number of Stellar Systems"},
        series: [
            {id: "all", label: "All", color: "maroon", counts: [1, 3]},
            {id: "exo", label: "Hosts", color: "orange", counts: [0, 2]},
        ],
        edges: [0, 1, 3],
        x_range: [0, 3],
    };
    test("bars sit at the bin centres with the bins' widths, and the y range leaves room", () => {
        const figure = histFigure(data, false, false, false)!;
        const bar = figure.data[0] as {x: Array<number>; width: Array<number>};
        expect(bar.x).toEqual([0.5, 2]);
        expect(bar.width).toEqual([1, 2]);
        const [low, high] = figure.layout.yaxis?.range as [number, number];
        expect(low).toBe(0);
        expect(high).toBeCloseTo(3.6);
    });
    test("normalized, the bars are translucent and the y axis says so", () => {
        const figure = histFigure(data, true, false, false)!;
        expect((figure.data[0] as {opacity: number}).opacity).toBe(0.5);
        expect(figure.layout.yaxis?.title).toMatchObject({text: "Relative Frequency"});
    });
    test("no data, no figure", () => {
        expect(histFigure({...data, x_range: null}, false, false, false)).toBeNull();
    });
});

describe("the scatter figure", () => {
    test("counts stars in the title, and planets when the API counted them", () => {
        const base = {
            outputs: {name: ["a", "b"], xaxis: [1, 2], yaxis: [3, 4]},
            labels: {},
            axes: {
                xaxis: {label: "[Fe/H]", log: false, inverse: false},
                yaxis: {label: "[Si/H]", log: false, inverse: false},
            },
            star_count: 2,
            planet_count: null,
            is_loggable: {},
        };
        expect(scatterFigure(base, false)?.layout.title).toMatchObject({text: "2 stars selected"});
        expect(scatterFigure({...base, planet_count: 3}, false)?.layout.title).toMatchObject({
            text: "3 planets selected from 2 stars",
        });
        expect(scatterFigure({...base, outputs: {}}, false)).toBeNull();
    });
});

describe("the density figure", () => {
    const data: DensityData = {
        outputs: {name: ["a", "b", "c"], xaxis: [0, 1, 2], yaxis: [1, 2, 3]},
        labels: {xaxis: "[Fe/H]", yaxis: "[Si/H]"},
        axes: {
            xaxis: {label: "[Fe/H]", log: false, inverse: false},
            yaxis: {label: "[Si/H]", log: false, inverse: false},
        },
        star_count: 3,
        planet_count: null,
        is_loggable: {},
        bins: {
            xaxis: {start: 0, end: 2, size: 1, mode: "std dev"},
            yaxis: {start: 1, end: 3, size: 1, mode: "std dev"},
        },
        show_xyhist: false,
        color_palette: "HyPurple",
        color_scale: "Viridis",
        histogram_color: "#4e11b7",
        bin_tags: [],
    };
    test("carries the scatter plot's title, which names the saved image (issue #56)", () => {
        const figure = densityFigure(data, false)!;
        expect((figure.layout.title as {text: string}).text).toBe("3 stars selected");
        expect((densityFigure({...data, planet_count: 2}, false)!.layout.title as {text: string}).text).toBe(
            "2 planets selected from 3 stars",
        );
    });
    test("puts the date note on a line of its own under the colour bar, in a bottom margin 94 px deeper", () => {
        const figure = densityFigure(data, false)!;
        const note = figure.layout.annotations![0] as {text: string; yshift: number};
        expect(note.text).toMatch(/^Hypatia Catalog \d{4}-\d{2}-\d{2}$/);
        expect(note.yshift).toBe(-148);
        expect(figure.layout.height).toBe(50 + 509 + 160);
        expect(figure.layout.margin!.b).toBe(160);
    });
    test("fills the view beyond the bins with the colour of no stars, with no gridlines over the map (2026-12-06)", () => {
        const fill = (figure: Figure) => {
            const shape = figure.layout.shapes![0] as {xref: string; yref: string; layer: string; fillcolor: string};
            expect([shape.xref, shape.yref, shape.layer]).toEqual(["x domain", "y domain", "below"]);
            return shape.fillcolor;
        };
        for (const figure of [densityFigure(data, true)!, densityFigure({...data, show_xyhist: true}, true)!]) {
            expect(fill(figure)).toBe("#4e11b7");
            // the histogram strips white, as the other plots' (the owner's choice, 2026-12-06)
            expect(figure.layout.plot_bgcolor).toBe("white");
            expect(figure.layout.xaxis?.showgrid).toBe(false);
            expect(figure.layout.yaxis?.showgrid).toBe(false);
            expect(figure.layout.xaxis?.zeroline).toBe(false);
            expect(figure.layout.yaxis?.zeroline).toBe(false);
            const heatmap = figure.data.find((t) => t.type === "histogram2d") as {zmin: number; zauto: boolean};
            expect(heatmap.zmin).toBe(0);
            expect(heatmap.zauto).toBe(false);
        }
        // the strips' count axes as the other plots' strips: a black line, ticks outside, no zoom
        const strips = densityFigure({...data, show_xyhist: true}, true)!.layout as Record<
            string,
            Record<string, unknown>
        >;
        for (const axis of [strips.yaxis2, strips.xaxis2]) {
            expect(axis).toMatchObject(countAxisStyle(true)); // this figure is drawn with gridlines on
        }
        // the API names the colour; an older API's answer falls back to the histograms' colour
        expect(fill(densityFigure({...data, zero_color: "#000000"}, false)!)).toBe("#000000");
    });
    test("draws its axes' ticks and lines as the scatter plot does, so the tick labels lie on the same pixels (2026-12-06)", () => {
        // the scatter plot's axes; the map's are framed on all four sides besides
        const scatter = scatterFigure(
            {
                outputs: data.outputs,
                labels: {},
                axes: data.axes,
                star_count: 3,
                planet_count: null,
                is_loggable: {},
            },
            false,
        )!;
        const sameStyle = (axis: Record<string, unknown>, other: Record<string, unknown>) => {
            for (const key of [
                "ticks",
                "ticklen",
                "tickwidth",
                "linewidth",
                "showline",
                "linecolor",
                "tickfont",
                "automargin",
            ]) {
                expect(axis[key]).toEqual(other[key]);
            }
            expect(axis.ticklen).toBeUndefined(); // Plotly's 5 px, not the 6 px the map once had
            expect(axis.linewidth).toBeUndefined(); // Plotly's 1 px, not the 2 px frame
            expect((axis.title as {standoff: number}).standoff).toBe(15);
        };
        for (const figure of [densityFigure(data, false)!, densityFigure({...data, show_xyhist: true}, false)!]) {
            sameStyle(figure.layout.xaxis as Record<string, unknown>, scatter.layout.xaxis as Record<string, unknown>);
            sameStyle(figure.layout.yaxis as Record<string, unknown>, scatter.layout.yaxis as Record<string, unknown>);
            expect(figure.layout.xaxis?.mirror).toBe(true);
        }
    });
    test("drawn smaller, the colour bar keeps its distance under the plot area in pixels", () => {
        const bar = (scale: number) =>
            (densityFigure(data, false, scale)!.data[0] as {colorbar: {y: number}}).colorbar.y;
        expect(bar(1)).toBeCloseTo(-56.55 / 509);
        // half size: the plot is round(719 / 2) - 210 = 150 px tall, the bar 56.55 px under it
        expect(bar(0.5)).toBeCloseTo(-56.55 / 150);
    });
});
