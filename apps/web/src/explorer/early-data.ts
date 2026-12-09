/**
 * A script for the page's HTML that starts downloading what the first view needs while the HTML
 * is still being parsed, before any JavaScript bundle has arrived. The explorer then picks the
 * downloads up (data.ts, fetchJson) instead of starting them after it has loaded and mounted.
 *
 * It reads the layer from the URL with the same layer-to-variable table as the app, so it fetches
 * the values the first view will show. Anything it cannot start, the explorer fetches itself.
 */
import { DEFAULT_LAYER, LAYERS, layerVar, type LayerId } from "./copy";
import { DATA_BASE, FIRST_VIEW_FILES } from "./data";

/** For each layer, the variable shown per census interval and per year. */
export const EARLY_VARIABLES: Record<LayerId, { interval: string; annual: string }> =
  Object.fromEntries(
    LAYERS.map((layer) => [
      layer,
      { interval: layerVar(layer, "interval"), annual: layerVar(layer, "annual") },
    ]),
  ) as Record<LayerId, { interval: string; annual: string }>;

export const EARLY_DATA_SCRIPT = `(function () {
  try {
    var vars = ${JSON.stringify(EARLY_VARIABLES)};
    var query = new URLSearchParams(location.search);
    var layer = vars[query.get("layer")] || vars[${JSON.stringify(DEFAULT_LAYER)}];
    var variable = query.get("growth") === "annual" ? layer.annual : layer.interval;
    var files = ${JSON.stringify(FIRST_VIEW_FILES)}.concat(["values/" + variable + ".json"]);
    var started = {};
    files.forEach(function (name) {
      var download = fetch(${JSON.stringify(`${DATA_BASE}/`)} + name).then(function (response) {
        if (!response.ok) throw new Error("Could not load " + name + " (HTTP " + response.status + ")");
        return response.json();
      });
      download.catch(function () {});
      started[name] = download;
    });
    window.__popmapEarly = started;
  } catch (e) {}
})();`;
