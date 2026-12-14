# Working on HySite with an AI coding agent

HySite is the Hypatia Catalog website (hypatiacatalog.com): a web2py frontend, a Django API and a MongoDB
database, run with Docker Compose behind nginx. The README says how the server deploys it and the GitHub
wiki is the documentation. This file is for anyone working in a checkout with an AI agent such as Claude
Code, students included; it records how the project likes work to be done. Personal and machine-specific
notes belong in `CLAUDE.local.md` beside it, which git ignores.

## Who decides what

- **The maintainers** run the site and review every change. Ask them about the code, the server and
  the deployment.
- **The science team** decides everything about the data and everything a visitor reads: which parameters
  the menus offer and in what order; the table's columns and their defaults; the representative errors and
  any other number that stands in for a measurement; the bin rules, ranges and caps of the histograms; the
  colour scales; the solar normalizations; the words of every warning, label, Help, About and API page.
  **Check with them, a lot.** Propose a change with its reason, show it on a running copy of the site (a
  published port or a screenshot), and put *their* words in. Never invent scientific wording and merge it as
  if it were theirs; when you must draft text to keep a page coherent, say so plainly and mark it for
  review. When a sentence is handed to you, use it exactly.
- The science team's choices are kept in two files so they can find them later:
  `backend/hypatia/configs/website_settings.py` (the site's choices: menus, table, defaults, bin rules,
  warning words, colours) and `backend/hypatia/configs/params_units.toml` (one block per parameter: units,
  label, decimals, log, error). A new choice goes there, not into the code that uses it. The frontend reads
  them from the API's settings and summary endpoints and keeps no copies.
- `backend/hypatia/plots/2D_plotly.py` and `2D_plt.py` are the science team's prototypes, kept as examples
  to work from. The site does not import them. Leave them alone.

## Branches, commits, pushing

- Work on a branch named `claude/<topic>` (or `<your-name>/<topic>`), made from the branch a maintainer
  names. Merge it back into that branch with `--no-ff` once it is verified. Maintainers merge into `main`;
  an agent never merges into `main` and never pushes unless asked in so many words.
- One change per commit. The subject is a plain sentence saying what is now true ("The bin size box takes
  the width the histogram has"), then a blank line, then a paragraph on what was wrong and why this is the
  fix. Date a decision when you record one ("the science team's choice, 2026-11-03"). End with the
  `Co-Authored-By` trailer the tool gives you.
- No feature changes without asking. Bug fixes, documentation, tests and upgrades are welcome. Ask before
  changing a default a beginner relies on.
- The README stays short: what the project is, and where to go next (the wiki, the issue tracker, the code
  of conduct, the licence, the server's update job). How something works, how to run it and what a setting
  does belong in the wiki; write that as a wiki page in the wiki's clone (`HySite.wiki/`, under "Where things
  live"), and give the README a link at most. A maintainer's choice, 2026-12-13, when four sections an agent had added to the README
  were taken out again.
- Leave a hand-off note when a session ends mid-task: what is done, what is in flight, what the next
  session should do first.
- There is a credentialed repository outside of this sandbox. 
  The code can be pushed and pulled to that repository used by administrators of HypatiaCatalog. 
  This is where write and administrative actions are preformed by human credentialed users.

## Verify everything on a running site

The code is baked into the images: rebuild the service you changed before testing it.

- **The test stack** runs against a sample database and needs no credentials:
  `docker compose -p hysite-test --env-file test.env -f compose.yaml -f compose.test.yaml up --build --detach`,
  then `python3 scripts/smoke_test.py http://localhost:8081` for the web2py frontend and
  `python3 scripts/smoke_test.py next http://localhost:8083` for the Next.js one. Both frontends live on
  this branch and share the API: a fix goes to both, in one commit. Run the smoke tests after every change. Add
  a check for every behaviour you add or fix; check data as data (parse the JSON), not as a substring.
- **A refactor must change nothing.** Capture every page and endpoint before and after with
  `scripts/compare_pages.py` and compare; read every difference and account for it. For a Plotly figure,
  compare the data and layout as objects, not the HTML.
- **The full catalog**, when real value ranges matter: the default stack, `docker compose up --build
  --detach`, with a `.env` that names a database and a read-only user (see `example.env`). Treat those
  credentials as secrets: never print them, never use them for anything but the containers.
- **A pull request that changes what a visitor reads gets a review copy of the site.** Make a branch from the
  pull request's branch that is never merged or pushed (`claude/<topic>-highlight`). On it, wrap every piece of
  text the pull request adds or changes in a `<mark>`, one colour per kind: written by the agent and not yet
  approved; written by the agent and accepted; a correction, or words a person gave or the site already had. Put
  a banner on every page that says it is a review copy, explains the colours and links to each mark, and add a
  page for the text no page shows (the API's messages, the GitHub issue forms). Text inside a Plotly figure has
  no background: give an annotation a `bgcolor`, and draw a rectangle behind a title. Take the list of text from
  the diff, not from memory; remake the copy when the branch changes; expect the smoke test to fail only where a
  mark splits a phrase it looks for. Run the copy as a compose project of its own, on a published port, with a
  network name of its own (an extra `-f` file that renames `hynet`): two projects started with
  `compose.test.yaml` otherwise share `hysite-test-net` and answer each other's requests. Leave it up while the
  text is under review. First made for the issue #56 pull request, 2026-12-13.
- **Anything visual needs a picture.** A layout claim made from markup alone has been wrong before.
  Headless Chromium takes a screenshot of a page, including what ajax loads, with a command such as
  `chromium --headless=new --disable-gpu --hide-scrollbars --window-size=1400,1100 --virtual-time-budget=15000 --screenshot=out.png http://localhost:8081/hypatia/default/density`
  (add `--no-sandbox` inside a container); the agent can then look at the PNG. For clicking, typing and
  reading element positions, use a Playwright tool: the Playwright plugin for Claude Code, or
  `playwright-core` in Node. Keep the screenshots of a review together, dated, in a folder git ignores.
- A bug reported from a browser needs a browser to reproduce; a scripted request can pass while the page
  fails (the Enter-key bug of issue #35 was found that way).
- The agent's own test expectations deserve the same scrutiny as the code: when a check fails, ask whether
  it also fails on the version that works.

## Python

- f-strings for formatting. Single quotes where there is a choice; double quotes only when the string
  holds a single quote.
- The standard library or NumPy for calculations. No pandas, no new dependency for something NumPy does.
- Comments say why, in sentences, and name the decision and its date when the science team or a maintainer
  made one. Docstrings say what a function decides and where its inputs come from (for example "the API
  decided the axes; this only draws").
- Keep a rule in one place. If the frontend and the API both need to know something, the API decides and
  the frontend reads it from an endpoint.

## Where things live

- `backend/api/web2py/`: the API behind the frontend pages. `views.py` the endpoints, `data_process.py`
  the settings parsing and queries, `plots.py` and `density.py` the plot data and the bin rules, `table.py`
  the table, `settings.py` the settings model every frontend reads.
- `backend/hypatia/configs/`: `website_settings.py` and `params_units.toml` (the science team's files),
  `env_load.py` (environment), `file_paths.py`.
- `frontend-web2py/app/`: `controllers/default.py` (the pages and the plot fragments), `models/summary.py`
  (what the frontend reads from the API at start), `models/plot_plotly.py` (the figures; it only draws),
  `views/default/plot_page.html` (the one template behind the four plot pages), `plot_controls.html`,
  `plot.load` (the one plot fragment), `table.load`, `table_options.html`, `dropdown.load`, and the text
  pages `help.html`, `about.html`, `api.html`, `credits.html`.
- `scripts/`: `smoke_test.py`, `plot_check.js` and `table_header_check.js` (the browser checks, with
  Playwright), `compare_pages.py`, `make_test_data.py`, `refresh_versions.py`, `next_frontend.sh` (the Next.js
  container's switch), the Mongo backup and restore scripts. `mongo/test_data/` is the sample database.
- `backend/db_admin.py`: the database's users (the wiki page "Database users"). The test stack's API logs in as a user that
  can read only the `public` database, as the server's does, so a read of anything else fails the smoke test.
- `frontend/`: the Next.js frontend. `components/plot/figures.ts` draws the figures (the twin of
  `plot_plotly.py`), `components/plot/PlotControls.tsx` and `PlotPage.tsx` the pages around them.
- `compose.yaml` and `compose.test.yaml`; `example.env` documents the settings; `test.env` is the test
  stack's.
- `HySite.wiki/`: a clone of the GitHub wiki, which is a repository of its own with one Markdown file per page
  (`git clone https://github.com/HypatiaOrg/HySite.wiki.git` at the top of the checkout; git ignores it here).
  Edit the pages there and commit there, in the wiki's repository, not this one; a person pushes. Pull it and
  read the pages before saying what the wiki holds or lacks: a draft kept elsewhere can be older than the page.
  List the pages with `git ls-files`, not `ls`: a page whose name begins with a dot (the `.env` page) is hidden
  from `ls`, and on 2026-12-13 an agent called its links dead and wrote a second page.
  A page's file name is its title with hyphens, its address is `https://github.com/HypatiaOrg/HySite/wiki/`
  and the file name without `.md`, and a new page needs a link from `Home.md`. When the site changes what a
  page describes, the page changes in the same piece of work. A maintainer's choice, 2026-12-13.

## Traps

- web2py templates: `{{=x}}` escapes, `{{=XML(x)}}` does not; a `{{# comment }}` is one line only (a second
  line is run as code); models load in file-name order, so a model-level constant from `summary.py` is
  visible inside functions of `plot_plotly.py` but not at its top level; a `.load` fragment such as
  `dropdown.load` needs the variables the page's `LOAD()` passes, so a bare request to it fails, and that
  is not a bug.
- The frontend's session stores only the keys the API's settings model names; a new setting is added to
  the API's `DEFAULTS` or `TOGGLES`, never to the frontend alone.
- Never change a plot's axis range or the data's aspect ratio to make room for decoration. The Scatter, Target
  Lists and Density Map figures are one size with the histograms along the axes on or off, so the settings form
  beside them never moves: the histograms make the data area smaller inside the figure, with the same shape (the
  science team's request, 2026-12-13, in place of the choice of 2026-12-06 that the area kept its size and the
  figure grew). The sizes are in `website_settings.py`, the rule in `figure_geometry` of each frontend, and
  `scripts/plot_check.js` measures it in a browser.
- A lookup that failed is not an answer. The data pipeline stores "this star is not in the catalog" so that it
  need not ask again, and on 2026-12-13 it stored that for stars whose names the service could not resolve that
  day. Record an absence only when the service was reached and searched; when it was not, record nothing and
  say so in the run's output.
- A job at an outside archive can end in a state other than done or error (the Gaia archive's `ABORTED`, when a
  query passes its time limit). A loop that waits for a job names every state it can end in.
- The services the pipeline asks (SIMBAD, the Gaia archive, MAST, the NASA Exoplanet Archive) go down. A mirror
  or a switched-off source is a person's choice for a run (`SIMBAD_SERVER`, `GAIA_ARCHIVE_OFF`), never a
  silent fallback: a mirror can be an older copy.
- Files edited on a mounted folder can end up mode 600 and unreadable in an image: `chmod 644` after edits.
- `pgrep -f` and `pkill -f` from an agent's shell tool match the tool's own shell.
- The wiki's history, and old copies of its `.env` page, show a connection string with a username and password
  in the "Website and API" example. That database user was deleted long ago and the string opens nothing: it is
  not a leak, and it needs no report, no rotation and no rewriting of history. Agents kept raising it; a
  maintainer's answer, 2026-12-13. A login found anywhere else is still reported.
- Everything an agent reads goes to its model provider. Do not read secrets you do not need; redact `.env`
  values when you must look at the file.
