// Settings read when the server runs (compose.yaml), not when the site is built, so one image serves
// the test stack and production alike
export const DEBUG = process.env.DEBUG === "true";
// how long a fetched API response is reused on the server before it is fetched again
export const revalidateSeconds = 120;

// the API, from the server: the API container directly (API_BASE_SERVER), or a local stack through nginx
export function apiBaseURL(): string {
    const baseURL = (process.env.API_BASE_SERVER ?? "http://localhost/") + "hypatia/api/frontend/";
    if (DEBUG) {
        console.log("Using API base URL:", baseURL);
    }
    return baseURL;
}

// the homepage plot, drawn from the database when the API container starts, served by nginx
export const abundancesPlotURL = "/hypatia/api/static/plots/abundances.png";
