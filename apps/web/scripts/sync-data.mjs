// Copy the india-web bundle and the basemap from $POP_MAP_DATA into public/data/ (never committed),
// checking every file against its recorded SHA-256 first.
//
//   POP_MAP_DATA=C:\dev\pop-map\pop-map-data node scripts/sync-data.mjs
import { createHash } from "node:crypto";
import { copyFileSync, existsSync, mkdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const BUNDLE = "india-web@0.1.0";
const here = dirname(fileURLToPath(import.meta.url));
const publicData = join(here, "..", "public", "data");

const root = process.env.POP_MAP_DATA;
if (!root) {
  console.error(
    "Set POP_MAP_DATA to the data folder (for example C:\\dev\\pop-map\\pop-map-data).",
  );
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

const bundle = join(root, "web", BUNDLE);
const manifest = JSON.parse(readFileSync(join(bundle, "manifest.json"), "utf8"));
for (const [name, meta] of Object.entries(manifest.files)) {
  copyVerified(join(bundle, name), join(publicData, "india-web", name), meta.sha256);
}
copyFileSync(join(bundle, "manifest.json"), join(publicData, "india-web", "manifest.json"));
console.log(`${BUNDLE}: ${Object.keys(manifest.files).length} files verified and copied`);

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

const basemapDir = join(root, "raw", "protomaps-basemap");
const basemap = JSON.parse(readFileSync(join(basemapDir, "basemap.json"), "utf8"));
for (const file of basemap.files) {
  copyVerified(
    join(basemapDir, file.file),
    join(publicData, "basemap", file.serve_as),
    file.sha256,
  );
  console.log(`basemap: ${file.file} verified and copied as ${file.serve_as}`);
}
