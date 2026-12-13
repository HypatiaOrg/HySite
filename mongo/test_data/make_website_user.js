// Make the user the test stack's API logs in as: one that can read only what the website reads, the same
// as `python db_admin.py <user_name> --website` makes on a server (backend/db_admin.py, WEBSITE_SCOPES):
// the public database and the planet table of the metadata database.
// The mongo image runs this once, from /docker-entrypoint-initdb.d, when the data directory is empty.
//
// It is a test in itself. If the website's code ever reaches for another collection again (the star names
// and the TIC table were loaded by its imports until 2026-12-13), MongoDB refuses, the API fails, and the
// smoke test says so, here and in the server's weekly update job.
const user = process.env.WEBSITE_USERNAME;
const password = process.env.WEBSITE_PASSWORD;
const admin = db.getSiblingDB('admin');
admin.createRole({
    role: `${user}-read`,
    privileges: [{ resource: { db: 'metadata', collection: 'nea' }, actions: ['find'] }],
    roles: [],
});
admin.createUser({
    user: user,
    pwd: password,
    roles: [{ role: 'read', db: 'public' }, { role: `${user}-read`, db: 'admin' }],
});
print(`Made the website's read-only user: ${user}`);
