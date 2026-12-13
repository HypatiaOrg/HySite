"""
Make and delete the database's read-only users.

    python db_admin.py <user_name>                              can read every database (as before)
    python db_admin.py <user_name> --read public metadata.nea   can read only what is named
    python db_admin.py <user_name> --website                    can read only what the website reads
    python db_admin.py <user_name> --cert-reload                may only tell MongoDB to re-read its certificate
    python db_admin.py <user_name> --delete

It connects as the user in the environment (MONGO_USERNAME, MONGO_PASSWORD or CONNECTION_STRING), which
must be allowed to create users: the database's root user. Where the environment holds a user that only
reads, as the website's container does on the server, add --admin-login to be asked for the root user's
name and password instead; they are used for this run and kept nowhere. The new user's settings are written to
<user_name>.env, ready to be copied into a .env file; the password is never printed.
"""
import os
import string
import secrets
from datetime import datetime

import pymongo
from pymongo.errors import OperationFailure

from hypatia.configs.env_load import (MONGO_HOST, MONGO_PORT, connection_string, get_connection_string, current_user,
                                      CLIENT_TLS)

# A generated password is letters and digits only. Punctuation does not survive a .env file: Docker Compose
# reads a $ as the start of a variable and a quote or # as syntax, so MONGO_PASSWORD reached the containers
# changed (found 2026-12-13; only the percent-encoded CONNECTION_STRING came through whole). A hundred
# characters from sixty-two is far more than enough.
alphabet = string.ascii_letters + string.digits

# What the website's API reads, and nothing else: the catalog and its summary in the public database and
# the planet table of the metadata database (api/db.py opens these three collections). The star-name,
# TIC and other collections of the metadata database belong to the data pipeline. Until 2026-12-13 the
# website loaded the star names and the TIC table too, only because of what its imports imported; it no
# longer does (pipeline/star/targets.py, docker-entrypoint.sh).
WEBSITE_SCOPES = ['public', 'metadata.nea']
# A user that may read every database, the only kind this tool made before 2026-12-13.
READ_ANY_DATABASE = [{'role': 'readAnyDatabase', 'db': 'admin'}]


# the login this tool works with: the environment's, unless --admin-login asked for another
admin_connection_string = connection_string


def admin_db():
    return pymongo.MongoClient(admin_connection_string, tls=CLIENT_TLS)['admin']


def cert_role_name(user_name: str) -> str:
    """The name of the role that lets a user tell MongoDB to re-read its certificate; one role per user,
    so deleting the user can delete it too."""
    return f'{user_name}-cert'


def new_password(password: str = None) -> str:
    if password is None:
        password = ''.join(secrets.choice(alphabet) for _ in range(100))
    password = str(password)
    if not password:
        raise ValueError('Password must be a string')
    return password


def make_cert_reload_user(user_name: str, password: str = None, output_dir: str = '.'):
    """Make a user that may do one thing: the rotateCertificates command, which makes MongoDB re-read its
    certificate files without a restart. It can read no data and change nothing. It is for the server's
    certificate script (HyRoute bash/restart.sh), so that the root user's password need not be kept on the
    server for it (the owner's decision, 2026-12-13). Writes <user_name>.env into output_dir, with the two
    lines for the server's .env."""
    user_name = str(user_name)
    if not user_name:
        raise ValueError('User name must be a string')
    password = new_password(password)
    # written before the user is made, as for a read-only user
    env_file_name = os.path.join(output_dir, f'{user_name}.env')
    with open(os.open(env_file_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as env_file:
        env_file.write(f'# Created on: {datetime.now()}\n')
        env_file.write(f'#         by: {current_user}\n')
        env_file.write('#     can do: rotateCertificates (re-read the certificate), nothing else\n')
        env_file.write(f'MONGO_CERT_USERNAME={user_name}\n')
        env_file.write(f'MONGO_CERT_PASSWORD={password}\n')
    made_role = False
    try:
        admin_db().command('createRole', cert_role_name(user_name), roles=[],
                           privileges=[{'resource': {'cluster': True}, 'actions': ['rotateCertificates']}])
        made_role = True
        create_user(user_name=user_name, password=password, roles=[{'role': cert_role_name(user_name), 'db': 'admin'}])
    except Exception:
        os.remove(env_file_name)
        if made_role:
            admin_db().command('dropRole', cert_role_name(user_name))
        raise
    print(f'Certificate-reload user created: {user_name} (can do: rotateCertificates, nothing else)')
    print(f'Its settings are in {env_file_name}')


def scope_role_name(user_name: str) -> str:
    """The name of the role that holds a user's collection-level permissions; one role per user, so
    deleting the user can delete it too."""
    return f'{user_name}-read'


def roles_for_scopes(user_name: str, scopes: list[str]) -> tuple[list[dict[str, str]], list[dict]]:
    """Turn scopes into what MongoDB needs. A scope is a database name ('public': read all of it, MongoDB's
    built-in read role) or a database and one collection ('metadata.nea': read that collection only, which
    MongoDB allows only through a role made for the purpose). Returns the user's roles and the privileges
    of that made-for-the-purpose role, which is empty when every scope is a whole database."""
    roles = []
    privileges = []
    for scope in scopes:
        db_name, _, collection_name = scope.partition('.')
        if not db_name or scope.endswith('.'):
            raise ValueError(f"A scope is 'database' or 'database.collection', got '{scope}'")
        if db_name in {'admin', 'local', 'config'}:
            raise ValueError(f"The '{db_name}' database is MongoDB's own; a read-only user does not get it")
        if collection_name:
            privileges.append({'resource': {'db': db_name, 'collection': collection_name}, 'actions': ['find']})
        else:
            roles.append({'role': 'read', 'db': db_name})
    if privileges:
        roles.append({'role': scope_role_name(user_name), 'db': 'admin'})
    return roles, privileges


def create_user(user_name: str, password: str, roles: list[dict[str, str]]):
    result = admin_db().command('createUser', user_name, pwd=password, roles=roles)
    if result['ok'] == 0:
        raise ValueError(f'Failed to create user: {result}')


def make_read_only_user(user_name: str, password: str = None, scopes: list[str] = None, output_dir: str = '.'):
    """Make a user that can only read: everything when scopes is None, otherwise only the databases and
    collections the scopes name. Writes <user_name>.env into output_dir."""
    user_name = str(user_name)
    if not user_name:
        raise ValueError('User name must be a string')
    password = new_password(password)
    if scopes is None:
        roles, privileges = READ_ANY_DATABASE, []
        can_read = 'every database'
    else:
        roles, privileges = roles_for_scopes(user_name=user_name, scopes=scopes)
        can_read = ', '.join(scopes)
    # The file is written before the user is made: where the folder cannot be written (the API's container
    # is read-only on the server) this fails first, instead of leaving a user whose password nobody has.
    env_file_name = os.path.join(output_dir, f'{user_name}.env')
    user_connection_str = get_connection_string(user=user_name, password=password, host=MONGO_HOST, port=MONGO_PORT)
    with open(os.open(env_file_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as env_file:
        env_file.write(f'# Created on: {datetime.now()}\n')
        env_file.write(f'#         by: {current_user}\n')
        env_file.write(f'#   can read: {can_read}\n')
        env_file.write(f'MONGO_USERNAME={user_name}\n')
        env_file.write(f'MONGO_PASSWORD={password}\n')
        env_file.write(f'MONGO_HOST={MONGO_HOST}\n')
        env_file.write(f'MONGO_PORT={MONGO_PORT}\n')
        env_file.write(f'CONNECTION_STRING={user_connection_str}\n')
    made_role = False
    try:
        if privileges:
            admin_db().command('createRole', scope_role_name(user_name), privileges=privileges, roles=[])
            made_role = True
        create_user(user_name=user_name, password=password, roles=roles)
    except Exception:
        os.remove(env_file_name)
        if made_role:
            admin_db().command('dropRole', scope_role_name(user_name))
        raise
    print(f'Read only user created: {user_name} (can read: {can_read})')
    print(f'Its settings are in {env_file_name}')


def delete_user(user_name: str):
    db = admin_db()
    result = db.command('dropUser', user_name)
    if result['ok'] == 0:
        raise ValueError(f'Failed to delete user: {result}')
    for role_name in (scope_role_name(user_name), cert_role_name(user_name)):
        try:
            db.command('dropRole', role_name)
        except OperationFailure:
            # the user had no role of this kind
            pass
    print(f'User deleted: {user_name}')

if __name__ == '__main__':
    import argparse
    from getpass import getpass

    parser = argparse.ArgumentParser(description='Admin tools for the Hypatia MongoDB database')
    parser.add_argument('user_name', type=str, help='The name of the user modify')
    parser.add_argument('-d', '--delete', action='store_true', dest='do_delete',
                        help='Delete the user', default=False)
    parser.add_argument('-p', '--password', dest='input_password',action='store_true',
                        help='Triggers a prompt to enter a custom password.', default=False)
    parser.add_argument('-r', '--read', dest='scopes', nargs='+', metavar='SCOPE', default=None,
                        help='What the user may read: database names (public) and single collections '
                             '(metadata.nea). Without this option the user may read every database.')
    parser.add_argument('-w', '--website', dest='for_website', action='store_true', default=False,
                        help=f"The website's user: the same as --read {' '.join(WEBSITE_SCOPES)}")
    parser.add_argument('-c', '--cert-reload', dest='for_cert_reload', action='store_true', default=False,
                        help='A user that may only tell MongoDB to re-read its certificate '
                             '(for the certificate script of the server), and can read nothing.')
    parser.add_argument('-a', '--admin-login', dest='admin_login', action='store_true', default=False,
                        help="Ask for the root user's name and password, instead of using the login in the "
                             'environment. They are used for this run only.')
    parser.add_argument('-o', '--output-dir', dest='output_dir', type=str, default='.',
                        help='The folder for <user_name>.env (default: this folder).')
    args = parser.parse_args()
    if args.for_website and args.scopes:
        parser.error('--website and --read are two ways to say what the user may read; give one')
    if args.for_cert_reload and (args.for_website or args.scopes):
        parser.error('--cert-reload makes a user that reads nothing; leave out --website and --read')
    if args.admin_login:
        admin_connection_string = get_connection_string(user=input("The root user's name: "),
                                                        password=getpass("The root user's password: "),
                                                        host=MONGO_HOST, port=MONGO_PORT)
    if args.do_delete:
        delete_user(user_name=args.user_name)
    elif args.for_cert_reload:
        make_cert_reload_user(user_name=args.user_name, output_dir=args.output_dir,
                              password=getpass('Enter a password for the user: ') if args.input_password else None)
    else:
        if args.input_password:
            input_password = getpass('Enter a password for the user: ')
        else:
            input_password = None
        make_read_only_user(user_name=args.user_name, password=input_password,
                            scopes=WEBSITE_SCOPES if args.for_website else args.scopes,
                            output_dir=args.output_dir)
