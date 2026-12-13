import {describe, expect, test} from "vitest";
import {
    activeFilters,
    binsResetByChanges,
    compactFilters,
    defaultSettings,
    listOf,
    maxFilters,
    searchParamsFromSettings,
    settingsFromSearchParams,
    type SettingsSchema,
} from "@/lib/settings";
import {testFigureSettings} from "@/lib/figureSettings.testdata";

// a small model like the API's settings/ endpoint serves
const schema: SettingsSchema = {
    figure: testFigureSettings,
    defaults: {
        xaxis1: "Fe",
        xaxis2: "H",
        catalogs: [],
        star_list: [],
        tablecols: "Fe,C,O",
        show_all: true,
        ...Object.fromEntries(
            [1, 2, 3].flatMap((i) => [
                [`filter${i}_1`, "none"],
                [`filter${i}_2`, "H"],
                [`filter${i}_3`, ""],
                [`filter${i}_4`, ""],
            ]),
        ),
    },
    toggles: ["gridlines", "xaxislog", "show_all", "filter1_inv", "filter2_inv", "filter3_inv"],
    session_keys: [],
    fields: {},
    max_filters: 3,
};

describe("the defaults", () => {
    test("every value is a string, toggles are 'true' or 'false', lists are joined", () => {
        const settings = defaultSettings(schema);
        expect(settings.xaxis1).toBe("Fe");
        expect(settings.gridlines).toBe("false");
        expect(settings.show_all).toBe("true");
        expect(settings.catalogs).toBe("");
        expect(settings.tablecols).toBe("Fe,C,O");
    });
});

describe("the page URL", () => {
    test("holds only what differs from the defaults, and reads back to the same settings", () => {
        const settings = {
            ...defaultSettings(schema),
            xaxis1: "Ca",
            gridlines: "true",
            catalogs: "a;b",
            star_list: "HD 1;HD 2",
        };
        const params = searchParamsFromSettings(schema, settings);
        expect([...params.keys()].sort()).toEqual(["catalogs", "gridlines", "star_list", "xaxis1"]);
        expect(settingsFromSearchParams(schema, params)).toEqual(settings);
    });
    test("reads a toggle's 1 or on as true, and ignores names the model does not have", () => {
        const settings = settingsFromSearchParams(schema, new URLSearchParams("gridlines=1&xaxislog=on&nonsense=3"));
        expect(settings.gridlines).toBe("true");
        expect(settings.xaxislog).toBe("true");
        expect("nonsense" in settings).toBe(false);
    });
});

describe("lists", () => {
    test("split on ; except the table columns on ,", () => {
        expect(listOf({star_list: "HD 1; HD 2 ;"}, "star_list")).toEqual(["HD 1", "HD 2"]);
        expect(listOf({tablecols: "Fe,C"}, "tablecols")).toEqual(["Fe", "C"]);
    });
});

describe("the filters", () => {
    test("the model says how many, with 3 as the fallback", () => {
        expect(maxFilters(schema)).toBe(3);
        expect(maxFilters({...schema, max_filters: undefined})).toBe(3);
    });
    test("a cleared filter renumbers the rest from 1, keeping their values", () => {
        const settings = {
            ...defaultSettings(schema),
            filter1_1: "teff",
            filter1_3: "5000",
            filter2_1: "none",
            filter3_1: "dist",
            filter3_4: "100",
            filter3_inv: "true",
        };
        expect(activeFilters(settings, 3)).toEqual([1, 3]);
        const compact = compactFilters(schema, settings);
        expect(activeFilters(compact, 3)).toEqual([1, 2]);
        expect(compact.filter2_1).toBe("dist");
        expect(compact.filter2_4).toBe("100");
        expect(compact.filter2_inv).toBe("true");
        expect(compact.filter3_1).toBe("none");
        expect(compact.filter3_4).toBe("");
        expect(compact.filter3_inv).toBe("false");
    });
});

describe("the bin size boxes", () => {
    const current = {
        xaxis1: "Fe",
        xaxis2: "H",
        yaxis1: "Si",
        yaxis2: "H",
        xhist_bin_size: "0.2",
        yhist_bin_size: "0.3",
    };
    test("a changed axis parameter or denominator empties that axis's boxes; the other axis keeps its width", () => {
        expect(binsResetByChanges(current, {xaxis1: "teff"})).toEqual({xhist_bin_size: "", hist_bin_size: ""});
        expect(binsResetByChanges(current, {yaxis2: "Fe"})).toEqual({yhist_bin_size: ""});
    });
    test("the same parameter again, or another setting, resets nothing", () => {
        expect(binsResetByChanges(current, {xaxis1: "Fe", xaxis2: "H"})).toEqual({});
        expect(binsResetByChanges(current, {gridlines: "true"})).toEqual({});
    });
});
