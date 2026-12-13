// Figure settings for the unit tests only: what the API's settings endpoint served on 2026-12-13
// (hypatia/configs/website_settings.py, the section "the figures"). The site never reads this file; a changed
// setting there changes the site, not these tests, which check the drawing against whatever numbers they are given.
import type {FigureSettings} from "@/lib/settings";

export const testFigureSettings: FigureSettings = {
    plot_width: 750,
    plot_height: 625,
    plot_margin_left: 70,
    axis_font_size: 16,
    data_height: 509,
    margin_top: 50,
    margin_right: 30,
    margin_bottom: 66,
    histogram_strip: 130,
    histogram_gap: 13,
    histogram_margin_right: 15,
    histogram_opacity: 0.5,
    colorbar_side: 105,
    colorbar_side_gap: 15,
    colorbar_thickness: 20,
    legend_row: 22,
    legend_per_row: 5,
    density_bottom: 94,
    colorbar_gap: 56.55,
};
