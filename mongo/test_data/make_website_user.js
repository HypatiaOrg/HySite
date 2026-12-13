// Make the user the test stack's API logs in as: one that can read only what the website reads, the same
// as `python db_admin.py <user_name> --website` makes on a server (backend/db_admin.py, WEBSITE_SCOPES):
// the public database, which holds the catalog, its summary and the planet table.
// The mongo image runs this once, from /docker-entrypoint-initdb.d, when the data directory is empty.
//
// It is a test in itself. If the website's code ever reaches into another database again (it read the
// planet table from the metadata database, and its imports loaded the star names and the TIC table,
// until 2026-12-13), MongoDB refuses, the API fails, and the smoke test says so, here and in the server's
// weekly update job.
const user = process.env.WEBSITE_USERNAME;
const password = process.env.WEBSITE_PASSWORD;
db.getSiblingDB('admin').createUser({
    user: user,
    pwd: password,
    roles: [{ role: 'read', db: 'public' }],
});
print(`Made the website's read-only user: ${user}`);
