import {describe, expect, test} from "vitest";
import {axisRange, densityFigure, histFigure, scatterFigure, PLOT_HEIGHT} from "@/components/plot/figures";
import type {DensityData} from "@/lib/plotTypes";

describe("an axis range", () => {
    test("adds a 10 % margin each side", () => {
        expect(axisRange([0, 10])).toEqual({range: [-1, 11], type: "linear"});
    });
    test("inverted, the range is reversed", () => {
        expect(axisRange([0, 10], false, true).range).toEqual([11, -1]);
    });
    test("log: from the smallest positive value, in powers of ten; linear when nothing is positive", () => {
        const log = axisRange([1, 100], true);
        expect(log.type).toBe("log");
        expect(log.range[0]).toBeCloseTo(0);
        expect(log.range[1]).toBeCloseTo(Math.log10(109.9));
        expect(axisRange([-2, -1], true).type).toBe("linear");
    });
    test("one value still gives a range", () => {
        expect(axisRange([5]).range).toEqual([3.8, 6.2]);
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
    test("puts the date note on a line of its own under the colour bar, in a figure 20 px taller", () => {
        const figure = densityFigure(data, false)!;
        const note = figure.layout.annotations![0] as {text: string; yshift: number};
        expect(note.text).toMatch(/^Hypatia Catalog \d{4}-\d{2}-\d{2}$/);
        expect(note.yshift).toBe(-148);
        expect(figure.layout.height).toBe(PLOT_HEIGHT + 20);
        expect(figure.layout.margin!.b).toBe(160);
    });
    test("drawn smaller, the colour bar keeps its distance under the plot area in pixels", () => {
        const bar = (scale: number) =>
            (densityFigure(data, false, scale)!.data[0] as {colorbar: {y: number}}).colorbar.y;
        expect(bar(1)).toBeCloseTo(-0.13);
        // half size: the plot area is 323 - 210 = 113 px tall, the bar 56.55 px under it
        expect(bar(0.5)).toBeCloseTo(-56.55 / 113);
    });
});
