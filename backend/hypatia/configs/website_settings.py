"""
The website's choices, in one place for the science team: what the menus offer and in what order, what the
table shows, the plots' defaults, the histogram and density map rules, and the colours. The code that uses a
choice imports it from here (backend/api/web2py); the frontend reads the ones it needs from the settings
endpoint (/hypatia/api/frontend/settings/), so nothing is typed twice.

What belongs to one parameter (its units, label, decimals, whether it can be logarithmic, its representative
error) is in params_units.toml beside this file, one block per parameter.
"""
from hypatia.object_params import expected_params_dict

# ----- the menus: the stellar and planet parameters a visitor can filter by or put on an axis, in menu order
STELLAR_MENU = ['raj2000', 'decj2000', 'dist', 'x_pos', 'y_pos', 'z_pos', 'teff', 'logg',
                'sptype', 'sptype_num', 'vmag', 'bmag', 'bv', 'pm_ra', 'pm_dec', 'u_vel', 'v_vel', 'w_vel',
                'disk', 'disk_num', 'mass', 'rad']
# the planet letter last (2026-11-02); it is a name, not a number, so it is offered in the filter menus only
PLANET_MENU = ['pl_radius', 'pl_mass', 'period', 'semi_major_axis', 'eccentricity', 'inclination', 'planet_letter']
PLANET_AXIS_MENU = [param for param in PLANET_MENU if param != 'planet_letter']
# the menu choices that are words: the plot shows their ranked number instead
RANKED_STRING_PARAMS = {'sptype': 'sptype_num', 'disk': 'disk_num'}

# ----- the plots' first settings for a new visitor
DEFAULT_X_AXIS = ('Fe', 'H')
DEFAULT_Y_AXIS = ('Si', 'H')
DEFAULT_SOLARNORM = 'lodders09'
DEFAULT_STATISTIC = 'median'

# ----- the data table
# the columns a new visitor sees (2026-11-03); the table orders the elements by atomic number
DEFAULT_TABLE_COLUMNS = ['Fe', 'C', 'O', 'Na', 'Mg', 'Al', 'Si', 'S', 'Ca', 'Sc_II', 'Ti', 'Ni', 'Ba_II', 'Eu_II']
# the name, stellar and planet columns, in the order the table shows them (the planet order of 2026-11-03)
TABLE_NAMES = ['star_id', 'hd', '2mass', 'wds']
TABLE_STELLAR = ['raj2000', 'decj2000', 'x_pos', 'y_pos', 'z_pos', 'dist', 'disk', 'sptype', 'vmag', 'bv',
                 'u_vel', 'v_vel', 'w_vel', 'teff', 'logg', 'mass', 'rad']
TABLE_PLANET = ['planet_letter', 'pl_radius', 'pl_mass', 'period', 'semi_major_axis', 'eccentricity', 'inclination']
# the rows the page shows before "Load All", and the most cells it will show at all (the rest by download)
DEFAULT_TABLE_ROWS_TO_SHOW = 1000
MAX_TABLE_CELLS_TO_SHOW = 250_000

# ----- the histograms (the histogram page, and the ones along the axes of the other plots)
# the keywords a bin size box accepts; the first is what an empty or unreadable box means
BIN_TAGS = ['std dev', 'error']
# the "error" bin width of a stellar or planet parameter: its representative error, in its own units, from the
# parameter's "error" in params_units.toml (elements and ratios take theirs from the catalog summary instead)
PARAMETER_ERRORS = {param: float(fields['error']) for param, fields in expected_params_dict.items() if 'error' in fields}
# what a bin size box says when "error" is asked for a menu choice without one (RANKED_STRING_PARAMS: the plot
# shows the ranked number, which has an error): the number's label from params_units.toml
BIN_WARNINGS = {param: f'Please plot {expected_params_dict[number]["label"]}'
                for param, number in RANKED_STRING_PARAMS.items()}
# what a bin size box says while its axis is logarithmic (Plotly chooses the bins then; 2026-11-02)
LOG_BINS_WARNING = 'Logged bins chosen automatically'
# the most bins an axis gets: a narrower width than the range allows is widened to this many
MAX_BINS = 200
# what a bin size box says when the width it asked for was changed to fit the plotted range: widened to keep to
# MAX_BINS, or cut to the range itself; the box itself is set to the width used ({size}, {max_bins} the cap)
BIN_SIZE_WIDENED = 'Showing {max_bins} bin maximum'
BIN_SIZE_CUT = 'Showing 1 bin, the plotted range'
# the range of the bins: the whole data, a number of standard deviations about the mean, or a manual range
RANGE_MODES = ['full data', 'std dev', 'manual']
DEFAULT_SIGMA = 4.0
# the plotted range of an axis of the Scatter, Target Lists and Density Map plots: the data's lowest and highest
# value, padded by this fraction of their difference on each side. One rule for the three plots, from every star of
# the selection, so the three show the same view of the data and can be laid over each other (the owner's choice,
# 2026-12-06, answering question 2 of the issue #56 reply; the Scatter plot had padded by this fraction since the
# Bokeh plots)
AXIS_RANGE_MARGIN = 0.1
# the histogram page's series: a key, its legend label and its colour
HISTOGRAM_SERIES = [('all', 'All Hypatia', 'maroon'), ('exo_hosts', 'Exo-Hosts', 'orange')]

# ----- the figures: the sizes and places of what the plot pages draw, in pixels unless said otherwise. The API
# serves them with its settings (api.web2py.settings, "figure") and the frontend draws with them, keeping no copy
# (moved here from the frontend's plot_plotly.py at the review of 2026-12-13, so that they can be found)
# the plain figure, the histogram page's: its width and height, and the left margin, where the y axis line is
# (the pages' controls line up with it)
PLOT_WIDTH = 750
PLOT_HEIGHT = 625
PLOT_MARGIN_LEFT = 70
# the axis titles and tick labels: the 12pt of the Bokeh plots
AXIS_FONT_SIZE = 16
# The data area of the Scatter, Target Lists and Density Map plots: one size and one place in the figure for
# all three, whatever is drawn around it (the histograms along the axes, the colour bar, the legend), so the
# three plots show the same view of the data and can be laid over each other (the owner's choice, 2026-12-06,
# answering question 1 of the issue #56 reply; the API decides the axis ranges by one rule for the same reason).
# The area is what the Scatter plot had in its 750 by 625 figure: 650 by 509 px (the width is PLOT_WIDTH less the
# left and right margins), the y axis line at x = 70 and the top of the area 50 px down. A colour bar or legend
# rows go in the margins around it.
# With the histograms along the axes switched on, the figure stays the size it was, so the filters and buttons
# beside it stay where they are, and the data area is drawn smaller inside it, keeping its aspect ratio (the
# project scientist's request, 2026-12-13; until then the area kept its size and the figure grew around it, which
# pushed the settings form under the plot). The strip above the area is HISTOGRAM_STRIP px tall, HISTOGRAM_GAP px
# off; the strip beside it takes the width that is left, to HISTOGRAM_MARGIN_RIGHT px from the figure's edge.
DATA_HEIGHT = 509
MARGIN_TOP = 50
MARGIN_RIGHT = 30
# the bottom margin holds the tick labels and the axis title
MARGIN_BOTTOM = 66
# 87 px: two thirds of the 130 px the strips had until 2026-12-13, when the project scientist saw them at 130 px
# beside the smaller data area and found them too large
HISTOGRAM_STRIP = 87
HISTOGRAM_GAP = 13
# the right margin of a figure with the histograms on: less than MARGIN_RIGHT, so the histogram beside the plot
# stands closer to the settings form (requested 2026-12-13; the number is a first proposal, for review)
HISTOGRAM_MARGIN_RIGHT = 15
# the Target Lists plot's histograms, one per list, drawn over each other: how opaque each is (0 to 1)
HISTOGRAM_OPACITY = 0.5
# the Scatter plot's colour bar (a z axis): room beside the plot in the right margin for the bar, COLORBAR_SIDE_GAP
# px off the plot, its tick labels and its title; the bar is as tall as the data area. Until 2026-12-06 the bar
# lay 0.4 of the plot tall at the plot's edge, and once the margins stopped growing for it (the one view of the
# data) its labels and title were cut off at the figure's edge
COLORBAR_SIDE = 105
COLORBAR_SIDE_GAP = 15
COLORBAR_THICKNESS = 20
# the Target Lists legend under the plot: the height of one row, and the entries in a row
LEGEND_ROW = 22
LEGEND_PER_ROW = 5
# the Density Map's bottom margin beyond the other plots': the colour bar, its title and, on a line of its own,
# the "Hypatia Catalog <date>" note; the bar's top sits COLORBAR_GAP px under the data area
DENSITY_BOTTOM = 94
COLORBAR_GAP = 56.55

# ----- the colours
HYPATIA_PURPLE = '#4e11b7'
# the density map's colour scales a visitor can choose: Hypatia's own as colour stops, the others by their Plotly
# names; and the colour of the histograms along the map's axes for each scale
COLOR_PALETTES = {
    'HyPurple': [[0.0, HYPATIA_PURPLE], [0.2, '#6c5ce7'], [0.4, '#dfe6e9'], [0.6, '#81ecec'],
                 [0.8, '#92F7B0'], [0.9, '#F7C492'], [1.0, '#d63031']],
    'Viridis': 'Viridis',
    'Plasma': 'Plasma',
    'Cividis': 'Cividis',
    'Inferno': 'Inferno',
    'Turbo': 'Turbo',
}
DEFAULT_COLOR_PALETTE = 'HyPurple'
# the histograms take the first colour of the scale
HISTOGRAM_COLORS = {'Viridis': '#440154', 'Plasma': '#0d0887', 'Inferno': '#000004', 'Cividis': '#00224e',
                    'Turbo': '#30123b'}
DEFAULT_HISTOGRAM_COLOR = HYPATIA_PURPLE
