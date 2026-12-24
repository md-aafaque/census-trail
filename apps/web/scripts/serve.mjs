// Serve the built site, out/, on this computer the way a static host does: a folder gives its
// index.html, text is compressed, and a part of a file can be asked for (the background map is
// read that way).
//
//   pnpm build && pnpm --filter web start -p 3418
import { createReadStream, existsSync, readFileSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { brotliCompressSync, constants } from "node:zlib";

const { values } = parseArgs({
  options: { port: { type: "string", short: "p", default: "3000" } },
});
const out = fileURLToPath(new URL("../out/", import.meta.url));
if (!existsSync(join(out, "index.html"))) {
  console.error("There is no built site in apps/web/out. Run `pnpm build` first.");
  process.exit(2);
}

const TYPES = {
  ".css": "text/css",
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".json": "application/json",
  ".mjs": "text/javascript",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".txt": "text/plain; charset=utf-8",
  ".woff2": "font/woff2",
};
const compressed = new Map();

/** The file an address names, or null. */
function find(url) {
  let path;
  try {
    path = join(out, decodeURIComponent(new URL(url, "http://localhost").pathname));
  } catch {
    return null;
  }
  if (!path.startsWith(out) || !existsSync(path)) return null;
  if (!statSync(path).isDirectory()) return path;
  const index = join(path, "index.html");
  return existsSync(index) ? index : null;
}

function compress(file) {
  if (!compressed.has(file)) {
    const params = { [constants.BROTLI_PARAM_QUALITY]: 5 };
    compressed.set(file, brotliCompressSync(readFileSync(file), { params }));
  }
  return compressed.get(file);
}

const server = createServer((request, response) => {
  const found = find(request.url ?? "/");
  const file = found ?? join(out, "404.html");
  const status = found ? 200 : 404;
  const type = TYPES[extname(file)] ?? "application/octet-stream";
  const { size } = statSync(file);
  const headers = { "content-type": type, "cache-control": "no-cache", "accept-ranges": "bytes" };

  const range = /^bytes=(\d+)-(\d*)$/.exec(request.headers.range ?? "");
  if (found && range) {
    const start = Number(range[1]);
    const end = Math.min(range[2] ? Number(range[2]) : size - 1, size - 1);
    if (start > end) {
      response.writeHead(416, { "content-range": `bytes */${size}` }).end();
      return;
    }
    response.writeHead(206, {
      ...headers,
      "content-range": `bytes ${start}-${end}/${size}`,
      "content-length": end - start + 1,
    });
    createReadStream(file, { start, end }).pipe(response);
    return;
  }

  const accepts = String(request.headers["accept-encoding"] ?? "");
  if (/^text\/|json|svg/.test(type) && /\bbr\b/.test(accepts)) {
    const body = compress(file);
    response.writeHead(status, {
      ...headers,
      "content-encoding": "br",
      "content-length": body.length,
    });
    response.end(body);
    return;
  }
  response.writeHead(status, { ...headers, "content-length": size });
  createReadStream(file).pipe(response);
});

server.listen(Number(values.port), "localhost", () => {
  console.log(`Serving apps/web/out on http://localhost:${values.port}`);
});
