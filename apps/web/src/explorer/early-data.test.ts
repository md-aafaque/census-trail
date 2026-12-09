import { describe, expect, it, vi } from "vitest";
import { LAYERS, layerVar } from "./copy";
import { DATA_BASE, FIRST_VIEW_FILES } from "./data";
import { EARLY_DATA_SCRIPT, EARLY_VARIABLES } from "./early-data";

/** Run the page script against a fake page, and return what it asked to download. */
function run(search: string): { urls: string[]; started: Record<string, Promise<unknown>> } {
  const urls: string[] = [];
  const fetch = vi.fn((url: string) => {
    urls.push(url);
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ url }) });
  });
  const page: { __popmapEarly?: Record<string, Promise<unknown>> } = {};
  new Function("window", "location", "fetch", EARLY_DATA_SCRIPT)(page, { search }, fetch);
  return { urls, started: page.__popmapEarly ?? {} };
}

describe("the early-data script", () => {
  it("uses the app's own layer-to-variable table", () => {
    for (const layer of LAYERS) {
      expect(EARLY_VARIABLES[layer]).toEqual({
        interval: layerVar(layer, "interval"),
        annual: layerVar(layer, "annual"),
      });
    }
  });

  it("starts the first view's files and the values of the default layer", () => {
    const { urls } = run("");
    expect(urls).toEqual(
      [...FIRST_VIEW_FILES, "values/density.persons_per_km2.json"].map((f) => `${DATA_BASE}/${f}`),
    );
  });

  it("fetches the values of the layer in the link", () => {
    expect(run("?layer=growth&growth=annual").urls.at(-1)).toBe(
      `${DATA_BASE}/values/growth.annual_pct.json`,
    );
    expect(run("?layer=sexratio").urls.at(-1)).toBe(
      `${DATA_BASE}/values/sex_ratio.females_per_1000_males.json`,
    );
  });

  it("falls back to the default layer for a layer it does not know", () => {
    expect(run("?layer=religion").urls.at(-1)).toBe(
      `${DATA_BASE}/values/density.persons_per_km2.json`,
    );
  });

  it("leaves each download for the app to pick up by its path", async () => {
    const { started } = run("");
    expect(Object.keys(started)).toContain("geo-overview.topo.json");
    await expect(started["units.json"]).resolves.toEqual({ url: `${DATA_BASE}/units.json` });
  });
});
