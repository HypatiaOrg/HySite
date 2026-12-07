// The data route's handling of the API's answers, with the API stood in for by a stubbed fetch
import {afterEach, describe, expect, it, vi} from "vitest";
import {NextRequest} from "next/server";
import {POST} from "./route";

const post = (kind: string, body: string) =>
    POST(new NextRequest(`http://test/data/${kind}`, {method: "POST", body}), {params: Promise.resolve({kind})});

const upstream = (status: number, body: string, contentType = "application/json") =>
    vi.stubGlobal(
        "fetch",
        vi.fn(async () => new Response(body, {status, headers: {"Content-Type": contentType}})),
    );

describe("the data route", () => {
    afterEach(() => vi.unstubAllGlobals());

    it("passes the API's answer through with its content type", async () => {
        upstream(200, "[1]");
        const response = await post("scatter", JSON.stringify({xaxis1: "Fe"}));
        expect(response.status).toBe(200);
        expect(response.headers.get("Content-Type")).toBe("application/json");
        expect(await response.text()).toBe("[1]");
    });

    it("passes the API's 400 and its message through", async () => {
        upstream(400, "'notaparam' is not a parameter of the catalog", "text/plain; charset=utf-8");
        const response = await post("scatter", JSON.stringify({xaxis1: "notaparam"}));
        expect(response.status).toBe(400);
        expect(await response.text()).toContain("notaparam");
    });

    // Django's technical 500 page (DEBUG on) carries a traceback and every setting: not for the visitor
    it("answers a fixed 502 to an API failure, not the API's page", async () => {
        const error = vi.spyOn(console, "error").mockImplementation(() => {});
        upstream(500, "<html>Traceback (most recent call last) KeyError: 'nonexistent'</html>", "text/html");
        const response = await post("table", JSON.stringify({tablecols: "stellar", sort: "nonexistent"}));
        expect(response.status).toBe(502);
        expect(await response.text()).not.toContain("Traceback");
        expect(error).toHaveBeenCalledOnce();
    });

    it("refuses a body that is not an object", async () => {
        upstream(200, "[1]");
        for (const body of ["null", "[1]", "not json"]) expect((await post("scatter", body)).status).toBe(400);
        expect((await post("nothing", "{}")).status).toBe(404);
    });
});
