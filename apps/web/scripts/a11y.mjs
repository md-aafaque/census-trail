// Accessibility audit (M1.5): axe-core's WCAG 2.2 A and AA rules on the explorer's main states,
// in the installed Chrome. In each of them it also checks that the map's OpenStreetMap credit, which
// its licence requires, can be seen or opened, and that the top bar fits. Run against a production
// build:
//
//   pnpm build && pnpm start -p 3418
//   pnpm a11y http://localhost:3418
//
// Exits 1 if any state fails. axe covers what can be checked automatically; keyboard
// and screen-reader passes are still done by hand.
import { createRequire } from "node:module";
import puppeteer from "puppeteer-core";

const base = (process.argv[2] ?? "http://localhost:3418").replace(/\/$/, "");
const require = createRequire(import.meta.url);
const axePath = require.resolve("axe-core/axe.min.js");

const STATES = [
  ["map", "/", 1440, 900],
  ["place panel", "/?place=in.c2011.district.140", 1440, 900],
  ["table", "/?view=table&layer=growth&year=1991", 1440, 900],
  ["change map", "/?compare=change&from=1951", 1440, 900],
  ["side by side", "/?compare=swipe&from=1951", 1440, 900],
  ["years between censuses", "/?year=1986&between=1", 1440, 900],
  ["small laptop", "/", 1024, 768],
  ["tablet, place panel", "/?place=in.c2011.district.140", 820, 1100],
  ["phone, place sheet", "/?place=in.c2011.district.140", 390, 844],
  ["sources page", "/sources", 1280, 900],
  ["methodology page", "/methodology", 1280, 900],
];

/** In the page: whether the OpenStreetMap credit, or the button that opens it, is uncovered. */
function creditIsVisible() {
  const uncovered = (el) => {
    const box = el.getClientRects()[0];
    if (!box?.width) return false;
    const top = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
    return el.contains(top);
  };
  const links = [...document.querySelectorAll(".maplibregl-ctrl-attrib a")];
  const osm = links.filter((a) => a.textContent.includes("OpenStreetMap"));
  return [...osm, ...document.querySelectorAll(".maplibregl-ctrl-attrib-button")].some(uncovered);
}

/** In the page: controls in the top bar that are past the window's edge, or too small to use. */
function topBarFaults() {
  const bar = document.querySelector("header");
  const faults = [...bar.querySelectorAll("button, a, input")]
    .filter((el) => el.getBoundingClientRect().right > innerWidth)
    .map(
      (el) =>
        `"${el.getAttribute("aria-label") ?? el.textContent.trim()}" is off the edge of the top bar`,
    );
  const search = bar.querySelector("input");
  if (search && search.getBoundingClientRect().width < 120)
    faults.push("the search box in the top bar is too small");
  return faults;
}

/** Audit every state in one colour scheme, in a browser of its own. Returns the number of faults. */
async function audit(scheme) {
  const browser = await puppeteer.launch({
    executablePath:
      process.env.CHROME_PATH ?? "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: "new",
    args: [`--use-angle=${process.env.GPU_ANGLE ?? "d3d11"}`],
  });
  let failed = 0;
  for (const [name, path, w, h] of STATES) {
    const page = await browser.newPage();
    await page.setViewport({ width: w, height: h });
    await page.emulateMediaFeatures([{ name: "prefers-color-scheme", value: scheme }]);
    await page.goto(base + path, { waitUntil: "networkidle0", timeout: 120_000 });
    if (!path.startsWith("/sources") && !path.startsWith("/methodology")) {
      await page.waitForSelector('[data-map="ready"]', { timeout: 120_000 });
    }
    await new Promise((r) => setTimeout(r, 1500));
    await page.addScriptTag({ path: axePath });
    const result = await page.evaluate(async () =>
      // @ts-expect-error axe is injected above
      window.axe.run(document, {
        runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] },
      }),
    );
    const faults = result.violations.flatMap((x) => [
      `${x.id} [${x.impact}] ${x.help} — ${x.nodes.length} node(s)`,
      ...x.nodes
        .slice(0, 3)
        .map((n) => `  ${n.target.join(" ")}: ${n.failureSummary?.split("\n")[1] ?? ""}`),
    ]);
    failed += result.violations.length;
    const hasMap = !path.includes("view=table") && (await page.$("[data-map]"));
    const others = await page.evaluate(topBarFaults);
    if (hasMap && !(await page.evaluate(creditIsVisible)))
      others.push("the OpenStreetMap credit is hidden");
    failed += others.length;
    faults.push(...others);
    console.log(
      [
        `${faults.length ? "FAIL" : "ok  "} ${name} (${scheme}): ${result.violations.length} violation(s)`,
        ...faults.map((f) => `     ${f}`),
      ].join("\n"),
    );
    await page.close();
  }
  await browser.close();
  return failed;
}

// The two schemes run at the same time, which halves the wait.
const [light, dark] = await Promise.all([audit("light"), audit("dark")]);
process.exit(light + dark ? 1 : 0);
