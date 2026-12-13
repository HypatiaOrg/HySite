import json
import urllib.request


def api_setting_text(name: str, value) -> str:
    """A setting as the API reads it: a list is its items joined by ";" (the table columns by ","), as the
    settings model says and as the Next.js frontend sends it. urlencode wrote a list as Python text, so an
    empty star list went as "[]" and the API took it for a star named [] to exclude: a filter stage that
    changed the order the database returned the rows in (found 2026-12-06)."""
    if isinstance(value, (list, tuple, set)):
        return (',' if name == 'tablecols' else ';').join(str(item) for item in value)
    return value


def api_json(path: str, settings: dict | None = None, post: bool = False) -> dict:
    """A JSON response from the API's frontend endpoints, with the settings as the query or the form body."""
    url = f'{BASE_API_URL}{path}'
    if settings:
        settings = {name: api_setting_text(name, value) for name, value in settings.items()}
    data = urllib.parse.urlencode(settings).encode() if settings else None
    if data and not post:
        url, data = f'{url}?{data.decode()}', None
    with urllib.request.urlopen(urllib.request.Request(url, data=data, method='POST' if post else 'GET')) as response:
        return json.loads(response.read().decode(response.info().get_content_charset('utf-8')))


# the text pages keep no session state, so they set no session cookie and write no session file
def index():
    session.forget(response)
    return dict(counts=api_json('home/'))


def help():
    session.forget(response)
    # the catalog count in the text, like the home page's numbers
    return dict(counts=api_json('home/'))


def about():
    session.forget(response)
    return dict()


def nea():
    session.forget(response)
    return dict()


def credits():
    session.forget(response)
    return dict()


def api():
    """The API explanation page, at /api (routes.py)."""
    session.forget(response)
    return dict()


def fill_session_defaults():
    """Every setting the API's settings model names gets its default in the session where it has no value yet
    (a first visit, or a session from before a setting existed), and tablecols becomes the list the pages use."""
    for var_name, default_val in session_defaults_launch.items():
        session_value = session.__getattr__(var_name)
        if session_value is None:
            session[var_name] = default_val
    # splitting of strings into lists
    if isinstance(session.tablecols, str):
        session.tablecols = session.tablecols.split(',')


def init_session(is_targets: bool = False):
    fill_session_defaults()
    # function argumnents
    session['is_targets'] = is_targets


def launch():
    init_session()
    return dict()


def targets():
    init_session(is_targets=True)
    return dict()


def hist():
    init_session()
    return dict()


def density():
    init_session()
    return dict()


# the ids plot_page.html gives the parameter menus: three filters and the three axes. The fragment puts the id
# into element ids and the periodic table's onclick handlers as it is, so any other value is refused: a
# crafted link could otherwise run script on the page (security review, 2026-12-07)
DROPDOWN_IDS = {'filter1_', 'filter2_', 'filter3_', 'xaxis', 'yaxis', 'zaxis'}


def dropdown():
    if request.vars.id not in DROPDOWN_IDS:
        raise HTTP(400, 'The menu id is not one the pages use')
    return dict()


def get_settings() -> dict[str, any]:
    # make changes to the graph settings based on the session values
    all_settings = {}
    for graph_var in exported_session_vars:
        session_value = session.__getattr__(graph_var)
        if graph_var == 'statistic':
            all_settings['return_median'] = session_value == 'median'
        elif graph_var in toggle_graph_vars:
            # a toggle the visitor has not touched is None in a fresh session, and the figures take a bool: plotly.py
            # drops a None (showgrid=None), leaving plotly's template default, gridlines on under an unchecked "Show
            # gridlines" box, until the box is used once (on the live site; found 2026-12-06)
            all_settings[graph_var] = bool(session_value)
        else:
            all_settings[graph_var] = session_value
    return all_settings

# the plot fragments of the four plot pages share one view (plot.load): the figure, the bin size boxes' warnings
# and the id of the page's plot container
PLOT_FRAGMENT_VIEW = 'default/plot.load'


def bin_warnings(bins: dict | None, boxes: list) -> dict:
    """
    The warnings the API put on a page's bins, by bin size box (boxes: BIN_BOXES_XY or BIN_BOXES_HIST,
    models/plot_plotly.py): the "error" rule was asked for a menu choice without an error (Spectral Type, Disk),
    so the API binned by the standard deviation instead and says why (api.web2py.density.BIN_WARNINGS). The
    page shows the text next to the box, which keeps "error", so the rule applies as soon as another parameter
    is chosen.
    """
    bins = bins or {}
    return {box: bins[axis]['warning'] for box, axis in boxes if (bins.get(axis) or {}).get('warning')}


def bin_sizes_used(bins: dict | None, boxes: list) -> dict:
    """
    The bin widths the API changed to fit the plotted range (api.web2py.density.check_bin_size: "adjusted" on
    the bins), by bin size box, as text for the box. The page puts each into its box, and the session keeps
    it, so the box shows the width the histogram has and the next request asks for that width.
    """
    bins = bins or {}
    sizes = {box: f"{bins[axis]['size']:g}" for box, axis in boxes if (bins.get(axis) or {}).get('adjusted')}
    for box, size in sizes.items():
        session[box] = size
    return sizes


# the bin size boxes that belong to each axis: a new parameter on the axis puts its boxes back to the default rule
AXIS_BIN_BOXES = {'x': ('xhist_bin_size', 'hist_bin_size'), 'y': ('yhist_bin_size',)}


def plot_settings() -> dict[str, str]:
    """The session takes the settings the request sends. Returns the bin size boxes put back to the default
    (empty, the standard-deviation rule) because the request changed their axis's parameter or denominator, so
    the plot fragment can clear them on the page: a width typed or fitted for [Fe/H] means nothing for Teff
    (the science team's request, issue #56, 2026-11-06)."""
    all_request_vars = set(request.vars.keys())
    axes_before = {prefix: (session[f'{prefix}axis1'], session[f'{prefix}axis2']) for prefix in AXIS_BIN_BOXES}
    # set new session values (non-toggles controls) from the request; only known settings are kept
    for key in (all_request_vars - toggle_graph_vars) & session_request_vars:
        session[key] = request.vars[key]
    reset_boxes = {}
    for prefix, boxes in AXIS_BIN_BOXES.items():
        axis_sent = f'{prefix}axis1' in all_request_vars or f'{prefix}axis2' in all_request_vars
        if axis_sent and (session[f'{prefix}axis1'], session[f'{prefix}axis2']) != axes_before[prefix]:
            for box in boxes:
                session[box] = ''
                reset_boxes[box] = ''
    # toggles (checkboxes): a checked box is sent, an unchecked one is not. So a toggle in the request is
    # on, and a toggle that the sending form has (its "toggle_vars" list) but did not send is off. Toggles
    # that are not on that form keep their session value: the scatter page's form must not switch off the
    # targets page's lists or the histogram's normalization (issue #40). A request without "toggle_vars"
    # (the first load of a page's plot, or an older client) changes no toggle except the ones it sends.
    form_toggles = set((request.vars.toggle_vars or '').split(',')) & toggle_graph_vars
    for key in all_request_vars & toggle_graph_vars:
        session[key] = True
    for key in form_toggles - all_request_vars:
        session[key] = False
    # special parsing for lists as strings
    if (request.vars.graph_submit and not request.vars.catalogs):
        session.catalogs = []
    if request.vars.graph_submit and isinstance(session.catalogs, str):
        session.catalogs = [request.vars.catalogs]
    if isinstance(session.catalogs, str):
        try:
            session.catalogs = session.catalogs.split(',')
        except AttributeError:
            session.catalogs = []
    elif session.catalogs is None:
        session.catalogs = []
    return reset_boxes


def axis_args(axes: dict, prefixes: str) -> dict:
    """The keyword arguments the figure functions take for the axes the API decided (api.web2py.plots,
    axes_from_settings): each axis's label, for the axes named by prefixes ('xy', 'xyz'), and the colour (z)
    axis's log and inverse, which the Scatter plot's colour scale takes. The x and y axes' log and inverse are
    in their range and type, which the figures draw from the axes themselves (api.web2py.plots.axis_range), so
    the figures no longer take them (2026-12-07)."""
    args = {f'{prefix}_label': axes.get(f'{prefix}axis', {}).get('label', None) for prefix in prefixes}
    if 'z' in prefixes:
        zaxis = axes.get('zaxis', {})
        args.update(do_zlog=zaxis.get('log', False), zaxisinv=zaxis.get('inverse', False))
    return args


def graph():
    reset_boxes = plot_settings()
    settings = get_settings()
    graph_data = api_json('scatter/', settings)
    warnings = bin_warnings(graph_data.get('bins'), BIN_BOXES_XY)
    sizes = reset_boxes | bin_sizes_used(graph_data.get('bins'), BIN_BOXES_XY)
    # the plot: the API decided the labels and the log/inverted axes (api.web2py.plots); Plotly draws (models/plot_plotly.py)
    axes = graph_data['axes']
    outputs = graph_data['outputs']
    div, axis_types = create_plotly_scatter(name=outputs.get('name', []),
                                            xaxis=outputs.get('xaxis', []),
                                            yaxis=outputs.get('yaxis', []),
                                            zaxis=outputs.get('zaxis', []),
                                            star_count=graph_data.get('star_count', None),
                                            planet_count=graph_data.get('planet_count', None),
                                            has_zaxis='zaxis' in axes,
                                            do_gridlines=settings['gridlines'],
                                            bins=graph_data.get('bins'), show_hist=settings['show_scatter_hist'],
                                            axes=axes, **axis_args(axes, 'xyz'))
    log_bin_warnings(warnings, axis_types)
    response.view = PLOT_FRAGMENT_VIEW
    return dict(div=div, warnings=warnings, sizes=sizes, container='graph')


def graph_targets():
    reset_boxes = plot_settings()
    settings = get_settings()
    graph_data = api_json('targets/', settings)
    warnings = bin_warnings(graph_data.get('bins'), BIN_BOXES_XY)
    sizes = reset_boxes | bin_sizes_used(graph_data.get('bins'), BIN_BOXES_XY)
    # the plot: the API grouped the stars into layers and decided the axes (api.web2py.plots)
    axes = graph_data['axes']
    outputs = graph_data['outputs']
    div, axis_types = create_plotly_targets(xaxis=outputs.get('xaxis', []),
                                            yaxis=outputs.get('yaxis', []),
                                            layers=graph_data['layers'],
                                            number_of_targets=graph_data['number_of_targets'],
                                            do_gridlines=settings['gridlines'],
                                            bins=graph_data.get('bins'), show_hist=settings['show_targets_hist'],
                                            axes=axes, **axis_args(axes, 'xy'))
    log_bin_warnings(warnings, axis_types)
    response.view = PLOT_FRAGMENT_VIEW
    return dict(div=div, warnings=warnings, sizes=sizes, container='graph_targets')


def graph_hist():
    reset_boxes = plot_settings()
    settings = get_settings()
    graph_data = api_json('hist/', settings)
    warnings = bin_warnings({'xaxis': graph_data.get('bins')}, BIN_BOXES_HIST)
    sizes = reset_boxes | bin_sizes_used({'xaxis': graph_data.get('bins')}, BIN_BOXES_HIST)
    # the plot: the API made the series over shared bins (api.web2py.plots)
    labels = graph_data['labels']   # the API names them by axis: 'xaxis', 'yaxis'
    div = create_plotly_hist(series=graph_data['series'], edges=graph_data['edges'],
                                    x_range=graph_data['x_range'],
                                    x_label=labels.get('xaxis', None),
                                    normalize=settings['normalize'], xaxisinv=settings['xaxisinv'],
                                    do_gridlines=settings['gridlines'],
                                    )
    response.view = PLOT_FRAGMENT_VIEW
    return dict(div=div, warnings=warnings, sizes=sizes, container='hist')


def graph_density():
    reset_boxes = plot_settings()
    settings = get_settings()
    graph_data = api_json('density/', settings)
    warnings = bin_warnings(graph_data.get('bins'), BIN_BOXES_XY)
    sizes = reset_boxes | bin_sizes_used(graph_data.get('bins'), BIN_BOXES_XY)
    # the plot: the API chose the points, the bins, the colours and the axes (api.web2py.density)
    axes = graph_data['axes']
    outputs = graph_data['outputs']
    bins = graph_data['bins'] or {}
    div = create_plotly_density(xaxis=outputs.get('xaxis', []),
                                yaxis=outputs.get('yaxis', []),
                                x_bins=bins.get('xaxis', None), y_bins=bins.get('yaxis', None),
                                color_scale=graph_data['color_scale'],
                                histogram_color=graph_data['histogram_color'],
                                zero_color=graph_data.get('zero_color', None),
                                do_gridlines=settings['gridlines'],
                                show_xyhist=graph_data['show_xyhist'],
                                star_count=graph_data.get('star_count', None),
                                planet_count=graph_data.get('planet_count', None),
                                axes=axes, **axis_args(axes, 'xy'))
    response.view = PLOT_FRAGMENT_VIEW
    return dict(div=div, warnings=warnings, sizes=sizes, container='density')


def table():
    """The data table page component and its downloads. The table itself is built by the API
    (backend/api/web2py/table.py); this function keeps the session and renders what comes back."""
    # a session that no plot page has set up yet (a direct request for the table page, or a bookmark) has no
    # settings, and tablecols was None here: the page answered with an internal error (found 2026-12-05)
    fill_session_defaults()
    # set new session values from the request; only known settings are kept
    all_request_vars = set(request.vars.keys())
    for key in all_request_vars & session_request_vars:
        session[key] = request.vars[key]
    # special parsing for lists as strings
    if request.vars.graph_submit and isinstance(session.catalogs, str):
        session.catalogs = [request.vars.catalogs]
    if isinstance(session.catalogs, str):
        try:
            session.catalogs = session.catalogs.split(',')
        except AttributeError:
            session.catalogs = []
    if isinstance(session.tablecols, str):
        session.tablecols = session.tablecols.split(',')
    for_download = bool(request.vars.download)
    # table sorting: a second click on the same column reverses the order
    if request.vars.sort:
        if session.orderby == request.vars.sort:
            session.reverse = not session.reverse
        else:
            session.reverse = False
        session.orderby = request.vars.sort
    table_settings = get_settings()
    table_settings.update(
        tablecols=','.join(session.tablecols),
        sort=session.orderby if request.vars.sort else None,
        reverse=session.reverse if request.vars.sort else False,
        show_targets=session.is_targets,
        showrows=bool(request.vars.showrows),
        download=for_download,
    )
    # the table from the API; a POST, since a star list can make the settings longer than a URL
    table_data = api_json('table/', table_settings, post=True)
    # on the page, a cell with hover text (the catalog values behind it) gets the hover wrapper
    formatted_table = []
    for row, row_hover in zip(table_data['rows'], table_data['hover']):
        formatted_table.append([
            table_cell(value=cell, hover_text=cell_hover, do_wrapper=not for_download) if cell_hover else cell
            for cell, cell_hover in zip(row, row_hover)])
    return dict(table=formatted_table, status=table_data['status'], columns=table_data['columns'],
                moreRows=table_data['moreRows'], totalRows=table_data['totalRows'],
                canLoadAll=table_data['canLoadAll'])
