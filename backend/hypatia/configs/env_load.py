import os
from getpass import getuser
from urllib.parse import quote

import dotenv

from hypatia.configs.file_paths import env_filename


# User information
current_user = getuser()

# Load the .env file
if os.path.exists(env_filename):
    dotenv.load_dotenv(env_filename)


def str_is_true(s: str) -> bool:
    return s.lower().strip() in ["true", "yes", "1"]

# MongoDB Configuration
MONGO_HOST = os.environ.get('MONGO_HOST', 'mongoDB')
MONGO_USERNAME = os.environ.get('MONGO_USERNAME', 'admin')
MONGO_PASSWORD = os.environ.get('MONGO_PASSWORD', 'super-not-secure')
MONGO_PORT = os.environ.get('MONGO_PORT', '27017')
MONGO_DATABASE = os.environ.get('MONGO_DATABASE', 'test')
MONGO_STARNAMES_COLLECTION = os.environ.get('MONGO_STARNAMES_COLLECTION', 'stars')
INTERACTIVE_STARNAMES = os.environ.get('INTERACTIVE_STARNAMES', 'True').lower() in {'true', '1', 't', 'y', 'yes', 'on'}
# The SIMBAD server the data pipeline asks, for a day when the main one (simbad.cds.unistra.fr, in Strasbourg)
# is down: simbad.harvard.edu is its mirror. Empty or not set: the main server. A mirror is a copy and can be
# a little behind, so it is a choice made for a run and never switched to silently.
SIMBAD_SERVER = os.environ.get('SIMBAD_SERVER', '').strip()
# The Gaia data releases the data pipeline does not ask the Gaia archive about, as numbers with commas between
# them (GAIA_ARCHIVE_OFF=1 for Data Release 1). The records already stored in the metadata database are still
# used; a star without a stored record gets no values from that release, and nothing is stored for it, so it
# is asked about again once the release is switched back on. Empty or not set: every release is asked about.
# The owner's request, 2026-12-13, when the archive could not answer Data Release 1 queries in its 60 seconds.
GAIA_ARCHIVE_OFF = {int(dr_number) for dr_number in os.environ.get('GAIA_ARCHIVE_OFF', '').replace(',', ' ').split()}
CONNECTION_STRING = os.environ.get('CONNECTION_STRING', 'none')
DEBUG = str_is_true(os.environ.get("DEBUG", "false"))
CLIENT_TLS = str_is_true(os.environ.get('CLIENT_TLS', 'true'))
if CONNECTION_STRING.lower() in {None, 'none', 'null', ''}:
    CONNECTION_STRING = None

def url_encode(string_to_encode: str, url_safe: str = "!~*'()") -> str:
    return quote(string_to_encode.encode('utf-8'), safe=url_safe)

def get_connection_string(user: str = MONGO_USERNAME, password: str = MONGO_PASSWORD,
                          host: str = MONGO_HOST, port: str | int = MONGO_PORT) -> str:
    return f'mongodb://{url_encode(user)}:{url_encode(password)}@{host}:{port}'

if CONNECTION_STRING is None:
    connection_string = get_connection_string()
else:
    connection_string = CONNECTION_STRING