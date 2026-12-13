import os
import re
import json
import urllib.parse
import urllib.request


class AttrDict(dict):
    def __init__(self, *args, **kwargs):
        super(AttrDict, self).__init__(*args, **kwargs)
        self.__dict__ = self

COMPOSE_PROFILES = set(os.environ.get('COMPOSE_PROFILES', '').split(','))
if 'api' in COMPOSE_PROFILES:
    BASE_URL_DEFAULT = 'http://localhost'
    BASE_URL = os.environ.get('BASE_API_URL', BASE_URL_DEFAULT)
else:
    BASE_URL = 'https://hypatiacatalog.com'
# the API's frontend endpoints (backend/api/web2py/, served as /hypatia/api/frontend/)
BASE_API_URL = f'{BASE_URL}/hypatia/api/frontend/'

webURL = urllib.request.urlopen(f'{BASE_API_URL}summary/')
param_data = json.loads(webURL.read().decode(webURL.info().get_content_charset('utf-8')))

units_and_fields = param_data['units_and_fields']
STELLAR_PARAM_TYPES = param_data['stellar_param_types']
PLANET_PARAM_TYPES = param_data['planet_param_types']
# the planet parameters for an axis menu: the filter menus offer all of PLANET_PARAM_TYPES
AXIS_PLANET_PARAM_TYPES = param_data['axis_planet_param_types']
ranked_string_params = param_data['ranked_string_params']
CATALOGS = [AttrDict(cat_dict) for cat_dict in param_data['catalogs']]
SOLAR_NORMS = [AttrDict(norm_dict) for norm_dict in param_data['solarnorms']]
element_data = param_data['element_data']
h_appended_names = [single_el['element_id'] + 'H' for single_el in element_data]
h_appended_names_set = set(h_appended_names)
targets_metadata = param_data['targets']

COL_PREFERRED_NAME = {}
COL_SHORT_DESC = {}
COL_LONG_DESC = {}
COL_UNITS = {}
for handle, param_defs in units_and_fields.items():
    COL_PREFERRED_NAME[handle] = param_defs['label']
    COL_SHORT_DESC[handle] = param_defs['label']
    COL_LONG_DESC[handle] = param_defs['hover']
    if 'units' in param_defs.keys():
        COL_UNITS[handle] = param_defs['units']
    else:
        COL_UNITS[handle] = ''

COL_PREFERRED_NAME['none'] = 'None'
COL_PREFERRED_NAME['H'] = 'H'
ELEMENT_BUTTON_LABELS = ['H']
for single_el in element_data:
    abv = single_el['abbreviation']
    el_id = single_el['element_id']
    ELEMENT_BUTTON_LABELS.append(abv)
    COL_PREFERRED_NAME[el_id] = abv
    COL_LONG_DESC[el_id] = single_el['element_name']
    COL_SHORT_DESC[el_id] = abv


periodicTable = [
    ['H' ,None,None,None,None,None,None,None,None,None,None,None,None,None,None,None,None,'He'],
    ['Li','Be',None,None,None,None,None,None,None,None,None,None,'B' ,'C' ,'N' ,'O' ,'F' ,'Ne'],
    ['Na','Mg',None,None,None,None,None,None,None,None,None,None,'Al','Si','P' ,'S' ,'Cl','Ar'],
    ['K' ,'Ca','Sc','Ti','V' ,'Cr','Mn','Fe','Co','Ni','Cu','Zn','Ga','Ge','As','Se','Br','Kr'],
    ['Rb','Sr','Y' ,'Zr','Nb','Mo','Tc','Ru','Rh','Pd','Ag','Cd','In','Sn','Sb','Te','I' ,'Xe'],
    ['Cs','Ba','Lu','Hf','Ta','W' ,'Re','Os','Ir','Pt','Au','Hg','Tl','Pb','Bi','Po','At','Rn'],
    ['Fr','Ra','Lr','Rf','Db','Sg','Bh','Hs','Mt','Ds','Rg','Cn','Nh','Fl','Mc','Lv','Ts','Og'],
    [None,None,None,None,None,None,None,None,None,None,None,None,None,None,None,None,None,None],
    [None,None,'La','Ce','Pr','Nd','Pm','Sm','Eu','Gd','Tb','Dy','Ho','Er','Tm','Yb',None,None],
    [None,None,'Ac','Th','Pa','U' ,'Np','Pu','Am','Cm','Bk','Cf','Es','Fm','Md','No',None,None],
]


name_handles_labels = {'star_id': 'Name', 'hd': 'HD', '2mass': '2MASS', 'wds': 'WDS'}
name_handles_labels['aliases'] = 'All Names'
name_handles_labels['nea_name'] = 'NEA Name'
name_handles_labels['planet_letter'] = 'Planet Letter'
# the settings model (names, defaults, which are toggles) comes from the API: one definition for every frontend
settingsURL = urllib.request.urlopen(f'{BASE_API_URL}settings/')
settings_data = json.loads(settingsURL.read().decode(settingsURL.info().get_content_charset('utf-8')))
toggle_graph_vars = set(settings_data['toggles'])
session_defaults_launch = settings_data['defaults']
# the table's default columns (the Reset button; api.web2py.settings DEFAULTS, a comma-separated string)
DEFAULT_TABLECOLS = session_defaults_launch['tablecols'].split(',')
exported_session_vars = sorted(set(session_defaults_launch.keys()) | toggle_graph_vars)
# the request variables that may be saved in the session; other variables a request sends are ignored
session_request_vars = set(settings_data['session_keys'])
# the density page's controls: the colour scales and the bin size keywords, as the settings model names them
DENSITY_COLOR_PALETTES = settings_data['fields']['color_palette']['choices']
DENSITY_BIN_TAGS = settings_data['fields']['xhist_bin_size']['keywords']
# the words and colours the plots draw with, as the website's settings name them (hypatia.configs.website_settings)
LOG_BINS_WARNING = settings_data['words']['log_bins_warning']
HYPATIA_PURPLE = settings_data['colors']['hypatia_purple']
# the sizes and places of what the plot pages draw (the section "the figures" of the same file): the templates and
# the functions of plot_plotly.py use them under these names. They are read here, not in plot_plotly.py, since
# that model loads before this one
FIGURE = settings_data['figure']
PLOT_WIDTH, PLOT_HEIGHT, PLOT_MARGIN_LEFT = FIGURE['plot_width'], FIGURE['plot_height'], FIGURE['plot_margin_left']
AXIS_FONT_SIZE = FIGURE['axis_font_size']
DATA_HEIGHT = FIGURE['data_height']
MARGIN_TOP, MARGIN_RIGHT, MARGIN_BOTTOM = FIGURE['margin_top'], FIGURE['margin_right'], FIGURE['margin_bottom']
# the data area's width: the plain figure's, less its left and right margins
DATA_WIDTH = PLOT_WIDTH - PLOT_MARGIN_LEFT - MARGIN_RIGHT
HISTOGRAM_STRIP, HISTOGRAM_GAP = FIGURE['histogram_strip'], FIGURE['histogram_gap']
HISTOGRAM_MARGIN_RIGHT = FIGURE['histogram_margin_right']
HISTOGRAM_OPACITY = FIGURE['histogram_opacity']
COLORBAR_SIDE, COLORBAR_SIDE_GAP = FIGURE['colorbar_side'], FIGURE['colorbar_side_gap']
COLORBAR_THICKNESS = FIGURE['colorbar_thickness']
LEGEND_ROW, LEGEND_PER_ROW = FIGURE['legend_row'], FIGURE['legend_per_row']
DENSITY_BOTTOM, COLORBAR_GAP = FIGURE['density_bottom'], FIGURE['colorbar_gap']

for name_handle, name_label in name_handles_labels.items():
    COL_PREFERRED_NAME[name_handle] = name_label
    COL_SHORT_DESC[name_handle] = name_label


def is_true_string(value: str) -> bool:
    return value.lower() in {'true', 'yes', '1', 'on', 't', 'y'}


def build_periodic_table(table_id='pt', show_species: bool = False, allow_h: bool = False):
    """The periodic table of buttons for a menu. table_id goes into the buttons' ids, classes and onclick
    handlers as it is: dropdown() only accepts the ids the pages use, and this refuses anything but a plain
    word in case another caller is added (security review, 2026-12-07)."""
    if not re.fullmatch(r'[A-Za-z0-9_-]+', table_id):
        raise ValueError(f'The table id {table_id!r} is not a plain word')
    supported_elements = list(h_appended_names)
    supported_elements_set = set(h_appended_names_set)
    if allow_h:
        hh_str = 'HH'
        supported_elements.append(hh_str)
        supported_elements_set.add(hh_str)
    result = "<table style='margin:0px 10px'>"
    for period in periodicTable:
        result += "<tr style='height:10px'>"
        for element in period:
            result += '<td>'
            if element is not None:
                has_i = element + 'H' in supported_elements_set
                has_ii = element + '_IIH' in supported_elements_set
                if has_i and has_ii and show_species:
                    result += "<nobr><btn title='%(desc)s' class='btn btn-default btn-xs btn-%(table_id)s' id='%(table_id)s-%(element)s' onclick='pick(\"%(table_id)s\",\"%(element)s\")'>%(element)s</btn><btn title='%(desc)s (II)' class='btn btn-default btn-xs btn-%(table_id)s' id='%(table_id)s-%(element)s_II' onclick='pick(\"%(table_id)s\",\"%(element)s_II\")'> II</btn><nobr>" % dict(table_id=table_id,element=element,desc=COL_LONG_DESC.get(element, {}))
                elif has_i or (has_ii and not show_species):
                    result += "<btn title='%(desc)s' class='btn btn-default btn-xs btn-%(table_id)s' id='%(table_id)s-%(element)s' onclick='pick(\"%(table_id)s\",\"%(element)s\")'>%(element)s</btn>" % dict(table_id=table_id,element=element,desc=COL_LONG_DESC.get(element, {}))
                elif has_ii and show_species:
                    result += "<nobr>%(element)s<btn title='%(desc)s' class='btn btn-default btn-xs btn-%(table_id)s' id='%(table_id)s-%(element)s_II' onclick='pick(\"%(table_id)s\",\"%(element)s_II\")'> II</btn></nobr>" % dict(table_id=table_id,element=element,desc=COL_LONG_DESC.get(element + '_II', {}))
                else:
                    result += element
            result += '</td>'
        result += '</tr>'
    result += '</table>'
    return result


table_cell_base = '<b style="cursor:pointer" data-html="true" title="'
table_cell_end = '</b>'


def table_cell(value: float | str | None = None,
               hover_text: str = None,
               do_wrapper: bool = False):
    if do_wrapper and hover_text is not None:
        html_str = f'{table_cell_base}{hover_text}">{value}{table_cell_end}'
        return XML(html_str)
    else:
        return value
