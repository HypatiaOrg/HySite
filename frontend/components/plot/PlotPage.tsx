"use client";
// A plot page: the settings form, the figure and the data table. The settings are the page's state and
// its URL (a shareable link); every change asks the API for the plot and the table again.
import React, {useCallback, useEffect, useMemo, useState} from "react";
import {useElementWidth} from "@/components/plot/useElementWidth";
import type {PlotSelectionEvent, PlotlyHTMLElement} from "plotly.js";
import type {Summary} from "@/lib/summary";
import type {Settings, SettingsSchema} from "@/lib/settings";
import {
    isOn,
    listOf,
    searchParamsFromSettings,
    compactFilters,
    isFilterSetting,
    activeFilters,
    maxFilters,
    defaultSettings,
    binsResetByChanges,
} from "@/lib/settings";
import type {ScatterData, TargetsData, HistData, DensityData, AxesBins} from "@/lib/plotTypes";
import {useFetchedData} from "@/components/plot/useFetchedData";
import {pointName} from "@/components/plot/plotlyInternals";
import {
    scatterFigure,
    targetsFigure,
    histFigure,
    densityFigure,
    type Figure,
    PLOT_CONFIG,
    figureGeometry,
    setFigureSettings,
    hasColorAxis,
} from "@/components/plot/figures";
import PlotlyFigure from "@/components/plot/PlotlyFigure";
import PlotControls from "@/components/plot/PlotControls";
import HoverLabels from "@/components/plot/HoverLabels";
import DataTable from "@/components/table/DataTable";
import Notices from "@/components/settings/Notices";
import {Toggle} from "@/components/settings/Controls";
import {
    FilterRows,
    AxisRow,
    SolarNormRow,
    StatisticRow,
    CatalogsRow,
    StarsRow,
    TargetSetsRow,
    SubmitRow,
} from "@/components/settings/Rows";
import {Label} from "@/components/settings/Controls";

export type PlotKind = "scatter" | "targets" | "hist" | "density";

// what the current settings apply beyond the axes, in a line under the plot: a changed catalog or star
// list often leaves the star count as it was, so this says that the request carried it
function applied(settings: Settings, summary: Summary, schema: SettingsSchema): string {
    const parts: Array<string> = [];
    const catalogs = listOf(settings, "catalogs").length;
    if (catalogs)
        parts.push(
            `${catalogs} catalog${catalogs > 1 ? "s" : ""} ${settings.cat_action === "only" ? "allowed only" : "excluded"}`,
        );
    const stars = listOf(settings, "star_list").length;
    if (stars)
        parts.push(
            `${stars} star${stars > 1 ? "s" : ""} ${settings.star_action === "only" ? "allowed only" : "excluded"}`,
        );
    const filters = activeFilters(settings, maxFilters(schema)).length;
    if (filters) parts.push(`${filters} filter${filters > 1 ? "s" : ""}`);
    const norm = summary.solarnorms.find((item) => item.id === settings.solarnorm);
    parts.push(
        norm
            ? `${norm.author}${norm.year ? ` (${norm.year})` : ""} normalization`
            : `${settings.solarnorm} normalization`,
    );
    parts.push(settings.statistic === "mean" ? "mean of the catalogs" : "median of the catalogs");
    return parts.join("; ");
}

type Props = {kind: PlotKind; schema: SettingsSchema; summary: Summary; initialSettings: Settings};

export default function PlotPage({kind, schema, summary, initialSettings}: Props) {
    const [settings, setSettings] = useState<Settings>(initialSettings);
    const {data, error, loading} = useFetchedData<ScatterData | TargetsData | HistData | DensityData>(kind, settings);
    const [plot, setPlot] = useState<PlotlyHTMLElement | null>(null);

    const change = useCallback(
        (changes: Record<string, string>) => {
            setSettings((current) => {
                // a changed axis puts its bin size boxes back to the default rule (lib/settings.ts)
                const next = {...current, ...binsResetByChanges(current, changes), ...changes};
                // a cleared or added filter: the filters in use are renumbered from 1
                return Object.keys(changes).some(isFilterSetting) ? compactFilters(schema, next) : next;
            });
        },
        [schema],
    );

    // the page URL follows the settings, so the plot is a link to share
    useEffect(() => {
        const query = searchParamsFromSettings(schema, settings).toString();
        const url = window.location.pathname + (query ? "?" + query : "");
        if (url !== window.location.pathname + window.location.search) window.history.replaceState(null, "", url);
    }, [schema, settings]);

    // the figures' sizes and places: the website's settings as the API serves them, handed to figures.ts, which
    // keeps no copy of them
    setFigureSettings(schema.figure);
    const gridlines = isOn(settings, "gridlines");
    // the histograms along the axes of the scatter and targets plots, and the site's purple, from the settings
    const showHist = isOn(settings, kind === "scatter" ? "show_scatter_hist" : "show_targets_hist");
    const purple = schema.colors?.hypatia_purple;
    // the plot box's width against the figure's: below 1, the figure is drawn smaller (a narrow window). The
    // figure's width is known once it is made; the density map's colour bar needs the scale before, so the
    // width it is measured against is the one of its own geometry (figures.ts)
    const [plotBox, plotBoxWidth] = useElementWidth<HTMLDivElement>();
    const figureWidthFor = (showHist: boolean) =>
        figureGeometry(
            showHist,
            0,
            kind === "scatter" && data && hasColorAxis(data as ScatterData) ? schema.figure.colorbar_side : 0,
        ).width;
    const scale = plotBoxWidth
        ? Math.min(1, plotBoxWidth / figureWidthFor(kind === "density" ? isOn(settings, "show_xyhist") : showHist))
        : 1;
    const figure: Figure | null = useMemo(() => {
        if (!data) return null;
        if (kind === "scatter") return scatterFigure(data as ScatterData, gridlines, {showHist, purple});
        if (kind === "targets") return targetsFigure(data as TargetsData, gridlines, {showHist, purple});
        if (kind === "density") return densityFigure(data as DensityData, gridlines, scale);
        return histFigure(data as HistData, isOn(settings, "normalize"), isOn(settings, "xaxisinv"), gridlines);
    }, [kind, data, gridlines, settings, showHist, purple, scale]);
    // the bins the API made, by axis, for the controls' warnings and widths (the histogram page has one set)
    const bins: AxesBins | null | undefined = useMemo(() => {
        if (!data) return null;
        if (kind === "hist") {
            const histBins = (data as HistData).bins;
            return histBins ? {xaxis: histBins, yaxis: histBins} : null;
        }
        return (data as ScatterData).bins;
    }, [kind, data]);

    // a box or lasso selection puts the selected stars into the star list
    const onSelected = useCallback(
        (event: PlotSelectionEvent | undefined) => {
            if (!event || !plot) return;
            const names = event.points
                .map((point) => pointName(plot, point.curveNumber, point.pointNumber))
                .filter((name): name is string => Boolean(name));
            if (names.length) change({star_list: names.join(";"), star_action: "only"});
        },
        [plot, change],
    );

    const forceRefresh = () => setSettings((current) => ({...current}));

    // the figure at its own size where the screen allows (750 by 625 plain; wider and taller with the histograms
    // along the axes, the colour bar or the legend around the one data area: figures.ts figureGeometry), scaled
    // down to the screen's width otherwise
    const figureWidth = figure?.layout.width ?? schema.figure.plot_width,
        figureHeight = figure?.layout.height ?? schema.figure.plot_height;
    const plotWidth = Math.round(figureWidth * scale),
        plotHeight = Math.round(figureHeight * scale);
    // no mode bar on a small figure: it would sit on the title, and its tools are for a mouse
    const plotConfig = useMemo(
        () => ({...PLOT_CONFIG, displayModeBar: scale < 0.8 ? false : ("hover" as const)}),
        [scale],
    );
    const sizedLayout = useMemo(
        () =>
            figure && {
                ...figure.layout,
                width: plotWidth,
                height: plotHeight,
                // less room for the axis titles on a small screen, on the histogram page alone: the other
                // figures' margins hold the colour bar, the legend or the note, and keep the data area in place
                ...(scale < 0.8 && kind === "hist" ? {margin: {l: 55, r: 20, t: 40, b: 50}} : {}),
            },
        [figure, plotWidth, plotHeight, scale, kind],
    );

    const pageTitle = {
        scatter: "Scatter plot",
        targets: "Target lists plot",
        hist: "Histogram",
        density: "Density map",
    }[kind];
    return (
        <div className="px-[30px] pb-8">
            {/* the page's heading, for the page's outline; the figure carries the visible title */}
            <h1 className="sr-only">{pageTitle} of the Hypatia Catalog</h1>
            {/* the plot at the left, the form beside it 20 pixels on, as the web2py page; the form drops under the
                plot on a narrow window */}
            <div className="flex flex-wrap gap-x-5 gap-y-6">
                <div ref={plotBox} style={{width: figureWidth, maxWidth: "100%"}}>
                    {/* mb-5: the 20 px under the plot that the web2py page has (plot_page.html); without it the
                        controls form, which starts 5 px up, lay over the x axis label on the histogram page
                        (2026-12-06) */}
                    <div
                        className={
                            "relative mb-5 flex items-center justify-center bg-[#dddddd] text-xl font-bold transition-opacity " +
                            (loading ? "opacity-50" : "")
                        }
                        style={{height: plotHeight}}
                    >
                        {error && <div className="p-4">The plot could not be loaded: {error}</div>}
                        {!error && data && !figure && <div>No data points to display</div>}
                        {!error && !data && <div>Loading...</div>}
                        {figure && sizedLayout && (
                            <div className="bg-white">
                                <PlotlyFigure
                                    data={figure.data}
                                    layout={sizedLayout}
                                    onSelected={onSelected}
                                    onDrawn={setPlot}
                                    config={plotConfig}
                                />
                                {figure.hoverLabels && <HoverLabels plot={plot} labels={figure.hoverLabels} />}
                            </div>
                        )}
                    </div>
                    {/* the plot's own controls: the histograms toggle, the bin sizes, the colour palette */}
                    <PlotControls
                        kind={kind}
                        schema={schema}
                        settings={settings}
                        bins={bins}
                        axisTypes={figure?.axisTypes}
                        onChange={change}
                    />
                    {/* what the plot was made with, beyond its axes: read out, not shown, so the page looks as the
                        web2py page did (the line can be shown again by dropping sr-only) */}
                    <p className="sr-only" aria-live="polite">
                        {loading ? "Updating: " : "Showing: "}
                        {applied(settings, summary, schema)}
                    </p>
                </div>

                <form
                    className="w-[453px] max-w-full"
                    onSubmit={(event) => {
                        event.preventDefault();
                        forceRefresh();
                    }}
                >
                    <Notices settings={settings} />
                    <FilterRows schema={schema} summary={summary} settings={settings} onChange={change} />
                    <AxisRow
                        axis="x"
                        label="X-axis:"
                        summary={summary}
                        settings={settings}
                        onChange={change}
                        allowLog={kind !== "hist"}
                    />
                    {kind !== "hist" && (
                        <AxisRow axis="y" label="Y-axis:" summary={summary} settings={settings} onChange={change} />
                    )}
                    {kind === "scatter" && (
                        <AxisRow
                            axis="z"
                            label="Z-axis (color):"
                            summary={summary}
                            settings={settings}
                            onChange={change}
                            allowNone
                        />
                    )}
                    {kind === "hist" && (
                        <div className="mb-5">
                            <Toggle
                                name="normalize"
                                label="Normalize the histogram"
                                checked={isOn(settings, "normalize")}
                                onChange={(on) => change({normalize: String(on)})}
                            />
                        </div>
                    )}
                    {kind === "targets" && <TargetSetsRow summary={summary} settings={settings} onChange={change} />}
                    <SolarNormRow summary={summary} settings={settings} onChange={change} />
                    <StatisticRow settings={settings} onChange={change} />
                    <CatalogsRow summary={summary} settings={settings} onChange={change} />
                    <StarsRow settings={settings} onChange={change} />
                    <div className="mb-5">
                        <Toggle
                            name="gridlines"
                            label="Show gridlines"
                            checked={gridlines}
                            onChange={(on) => change({gridlines: String(on)})}
                        />
                    </div>
                    <SubmitRow onSubmit={forceRefresh} />
                </form>
            </div>

            <DataTable
                summary={summary}
                settings={settings}
                onChange={change}
                showTargets={kind === "targets"}
                defaultColumns={defaultSettings(schema).tablecols}
            />
        </div>
    );
}
