// The browser asks the page's route handler (app/data/[kind]) for a plot's or the table's data, with the
// settings as JSON; the handler asks the API inside the network
export async function fetchData<T>(kind: string, settings: Record<string, string>): Promise<T> {
    const response = await fetch(`/data/${kind}`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(settings),
    });
    if (!response.ok) {
        throw new Error(`${kind}: the API answered ${response.status}`);
    }
    return response.json();
}
