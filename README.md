# HySite

A website and database for elemental abundance measurements of the [HypatiaCatalog.com](https://hypatiacatalog.com). 
This is a multi-service repository that contains all the data-sciences, API, and web development code.

Our documentation is at [GitHub wiki](https://github.com/HypatiaOrg/HySite/wiki). 
See this for installing and running this repository.

To report a bug or request and upgrade see [Issue Reports and Feature Requests](https://github.com/HypatiaOrg/HySite/issues)

For all interactions, be aware of our [Code of Conduct](https://github.com/HypatiaOrg/HySite/blob/main/CODE_OF_CONDUCT.md),
which is based on the [Contributor Covenant](https://www.contributor-covenant.org/). 
We are providing services beacuse we love astronomy and data, so please be respectful and kind to yourself as well as others so we can build something together.

Our [Apache 2.0 License](https://github.com/HypatiaOrg/HySite/blob/main/LICENSE), we welcome you to fork our repository and make your own version of our code.

## How the server deploys this

The production server pulls `main` weekly and deploys it only after a test: the job lives in the server's
repository, HyRoute (`update/update.sh`), and uses this repository's own tools, `scripts/refresh_versions.py`
for the newest images and packages (written to `versions.env` and the `requirements.lock` files, which git
ignores), `compose.test.yaml` with the sample database for the test stack, and `scripts/smoke_test.py` for
the checks. The wiki page "Keeping the server up to date" explains the job; to run it now on the server:
`~/HyRoute/update/run.sh`.

## The two frontends

`main` holds both frontends, and they share one API: the web2py site (`frontend-web2py/`), which is
hypatiacatalog.com, and the Next.js site (`frontend/`), which is shown at new.hypatiacatalog.com for a week at a
time while it is tried out. `scripts/next_frontend.sh on|off|status` switches the Next.js container on and off
by editing the `COMPOSE_PROFILES` line of `.env`; while it is off, new.hypatiacatalog.com sends visitors to the
main site with a temporary redirect. A fix goes to both frontends in one commit, and the weekly job tests both.

## The database's users

`backend/db_admin.py` makes and deletes the database's users. There are three kinds, each with the least it
needs, and each is written to a `<user_name>.env` file whose lines go into a `.env`; a password is never printed.

| Made with | Can do | Used by |
|---|---|---|
| `python db_admin.py <user_name> --website` | read the `public` database, nothing else | the website's API on the server |
| `python db_admin.py <user_name> --cert-reload` | tell MongoDB to re-read its certificate, nothing else | the server's certificate script (HyRoute `bash/restart.sh`), as `MONGO_CERT_USERNAME` and `MONGO_CERT_PASSWORD` |
| `python db_admin.py <user_name>` or `--read <database or database.collection> ...` | read every database, or only what is named | people and tools that only look |

`python db_admin.py <user_name> --delete` removes one, with its role. The tool logs in as the user of its
environment, which must be allowed to create users; add `--admin-login` to be asked for another login instead.
Users are made from a maintainer's own checkout: the server's `.env` holds only the website's user and the
certificate user, and no login that can write data or make users. `example.env` documents every setting.

## Where the website's data lives

The website reads one database, named by `MONGO_DATABASE` (`public` on the server): the catalog
(`hypatiaDB`), its summary (`summary`) and the planet table (`nea`). The `metadata` database belongs to the
data pipeline: the star names (`stars`), the TESS Input Catalog records (`tic`), the Gaia records
(`gaiadr1` to `gaiadr3`), the pipeline's working copy of the planet table (`nea`) and, since 2026-12-13, the
rows of the catalog file a run was made from (`catalogs`). A pipeline upload copies the planet table beside
the catalog it made, and `python update.py --publish` copies all three collections to the public database;
`python update.py --export-nea` is the one-off that copies the planet table alone.

## When a service the data pipeline asks is down

The pipeline asks SIMBAD, the Gaia archive, the NASA Exoplanet Archive and MAST. Two settings, in the shell or
the `.env`, keep a run going when one of them is not answering; both are choices for one run, and the pipeline
never makes them on its own.

- `SIMBAD_SERVER=simbad.harvard.edu` sends every SIMBAD query to a mirror. `simbad.idia.ac.za` is a second
  mirror; on 2026-12-13 it was an older copy of SIMBAD than the other two, so recently added stars can be
  missing from it. A run that stops because SIMBAD is down says so and names the mirrors.
- `GAIA_ARCHIVE_OFF=1` stops the run asking the Gaia archive about Data Release 1 (a list such as `1,2` is
  allowed). Stored Gaia records are still used; a star without one gets no values from that release and is
  asked about again when the release is switched back on.

The Gaia archive stops a query that runs longer than 60 seconds. When that happens the pipeline asks for the
same stars again in a batch half the size, down to one star at a time, printing a line each time ("Gaia DR2
slow mode: ..."), and keeps the size that worked for the rest of the run. A star whose names MAST cannot
resolve is not recorded as absent from the TESS Input Catalog; the run prints that the catalog was not
searched, and the star is asked about again in the next run.
