// Copy what the site loads from $POP_MAP_DATA into public/data/ (never committed), checking every
// file against its recorded SHA-256 first: the india-web bundle and the background map.
//
//   POP_MAP_DATA=/path/to/census-trail-data pnpm --filter web data:sync
//
// --without-basemap leaves the background map out. The districts then sit on a plain background:
// enough to try the site locally, but never deploy it that way.
import { createHash } from "node:crypto";
import { copyFileSync, existsSync, mkdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const BUNDLE = "india-web@0.5.1";
const BASEMAP = "basemap@0.1.0";
const here = dirname(fileURLToPath(import.meta.url));
const publicData = join(here, "..", "public", "data");

const root = process.env.POP_MAP_DATA;
if (!root) {
  console.error("Set POP_MAP_DATA to the data folder. The README explains how to build one.");
  process.exit(2);
}

function sha256(path) {
  return createHash("sha256").update(readFileSync(path)).digest("hex");
}

function copyVerified(from, to, expected) {
  const actual = sha256(from);
  if (actual !== expected) {
    console.error(`${from}: SHA-256 ${actual} does not match the recorded ${expected}`);
    process.exit(3);
  }
  mkdirSync(dirname(to), { recursive: true });
  copyFileSync(from, to);
}

function copyBundle(id) {
  const name = id.split("@")[0];
  const from = join(root, "web", id);
  if (!existsSync(join(from, "manifest.json"))) {
    console.error(`${from} not found. Build it: pnpm pipeline bundle ${name}`);
    if (id === BASEMAP) console.error("Or leave the background map out: --without-basemap");
    process.exit(2);
  }
  const { files } = JSON.parse(readFileSync(join(from, "manifest.json"), "utf8"));
  for (const [file, meta] of Object.entries(files)) {
    copyVerified(join(from, file), join(publicData, name, file), meta.sha256);
  }
  copyFileSync(join(from, "manifest.json"), join(publicData, name, "manifest.json"));
  console.log(`${id}: ${Object.keys(files).length} files verified and copied`);
  return from;
}

const bundle = copyBundle(BUNDLE);

// State and district names are drawn in Noto Sans Medium (state names in capitals): every
// character must fall in a glyph range vendored in public/glyphs/ (see its README).
const glyphDir = join(here, "..", "public", "glyphs", "Noto Sans Medium");
const { units } = JSON.parse(readFileSync(join(bundle, "units.json"), "utf8"));
const missing = new Set();
for (const { name } of units) {
  for (const ch of name + name.toUpperCase()) {
    const start = Math.floor(ch.codePointAt(0) / 256) * 256;
    const range = `${start}-${start + 255}`;
    if (!existsSync(join(glyphDir, `${range}.pbf`)))
      missing.add(`${range} (${JSON.stringify(ch)} in ${name})`);
  }
}
if (missing.size > 0) {
  console.error(`Unit names need glyph ranges that are not vendored: ${[...missing].join("; ")}`);
  process.exit(4);
}
console.log(`glyphs: every unit name is covered by the vendored Noto Sans Medium ranges`);

if (process.argv.includes("--without-basemap")) {
  console.log("background map left out: do not deploy this copy");
} else {
  copyBundle(BASEMAP);
}
