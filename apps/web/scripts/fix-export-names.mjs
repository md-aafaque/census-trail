// Runs after `next build`. On Windows, Next 16.5.0 writes some of the files that a click on a link
// loads as sources/__next.sources/__PAGE__.txt, where the browser asks for
// sources/__next.sources.__PAGE__.txt. Give them that name. Elsewhere there is nothing to rename.
import { readdirSync, renameSync, rmSync } from "node:fs";
import { join, sep } from "node:path";
import { fileURLToPath } from "node:url";

const out = fileURLToPath(new URL("../out/", import.meta.url));
const folders = new Set();

for (const entry of readdirSync(out, { recursive: true, withFileTypes: true })) {
  if (!entry.isFile()) continue;
  const path = join(entry.parentPath, entry.name);
  const parts = path.slice(out.length).split(sep);
  const start = parts.findIndex((part) => part.startsWith("__next."));
  if (start < 0 || start === parts.length - 1) continue;
  const home = join(out, ...parts.slice(0, start));
  renameSync(path, join(home, parts.slice(start).join(".")));
  folders.add(join(home, parts[start]));
}
for (const folder of folders) rmSync(folder, { recursive: true });
