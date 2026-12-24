// Make the picture that shows when a link to the site is shared (src/app/opengraph-image.png): the
// site's own map of density in 2011, with its name, key and credits. Run it against a production
// build, in the installed Chrome, then build again:
//
//   pnpm build && pnpm --filter web start -p 3418
//   pnpm --filter web preview-picture http://localhost:3418
//
// Retake it when the map, its colours or its credits change.
import { statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer-core";

const base = (process.argv[2] ?? "http://localhost:3418").replace(/\/$/, "");
const file = fileURLToPath(new URL("../src/app/opengraph-image.png", import.meta.url));
/** The size that LinkedIn, WhatsApp and the others show uncropped. */
const [WIDTH, HEIGHT] = [1200, 630];
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

const browser = await puppeteer.launch({
  executablePath:
    process.env.CHROME_PATH ?? "C:/Program Files/Google/Chrome/Application/chrome.exe",
  headless: "new",
  args: [`--use-angle=${process.env.GPU_ANGLE ?? "d3d11"}`],
});
const page = await browser.newPage();
await page.setViewport({ width: WIDTH, height: HEIGHT });
await page.emulateMediaFeatures([{ name: "prefers-color-scheme", value: "light" }]);
// The map alone fills the window. The legend stays in the page, unseen: its key is used below.
await page.evaluateOnNewDocument(() => {
  document.addEventListener("DOMContentLoaded", () => {
    const style = document.createElement("style");
    style.textContent = `
      header, footer { display: none !important }
      main > div:not(:has(canvas)), .maplibregl-control-container { visibility: hidden !important }`;
    document.head.append(style);
  });
});
await page.goto(base, { waitUntil: "networkidle0" });
await page.waitForSelector('[data-map="ready"]');

// One step out, so India leaves room around it and the names of states, too small to read in a
// preview, are not drawn. Then to the right, to make room for the text.
const [x, y] = [WIDTH / 2, HEIGHT / 2];
await page.mouse.move(x, y);
await page.mouse.wheel({ deltaY: 100 });
await pause(800);
await page.mouse.down();
await page.mouse.move(x + 278, y, { steps: 12 });
await pause(300); // no swing after letting go
await page.mouse.up();
await page.mouse.move(4, 4); // off the districts, so none is outlined

await page.evaluate(() => {
  const legend = document.querySelector('section[aria-label="Legend"]');
  const key = legend.querySelector("svg.overflow-visible").cloneNode(true);
  key.querySelectorAll("rect.fill-ink-3").forEach((bar) => bar.remove()); // the small histogram
  const hatched = [...legend.querySelectorAll("li")].find((li) =>
    /not enumerated/i.test(li.textContent),
  );
  const card = document.createElement("section");
  card.style.cssText = `position: absolute; inset: 0 auto 0 0; width: 556px; z-index: 50;
    display: flex; flex-direction: column; padding: 60px 0 32px 60px; color: var(--ink);
    font-variant-numeric: proportional-nums;
    background: var(--surface); border-right: 1px solid var(--line);`;
  card.innerHTML = `
    <p style="font: 600 78px/1 var(--font-source-serif); letter-spacing: -0.025em">Census Trail</p>
    <p style="font-size: 32px; line-height: 1.36; margin-top: 26px; width: 440px; color: var(--ink-2)">
      An independent atlas of India’s population at every census, 1901–2011</p>
    <p style="font-size: 20px; font-weight: 600; margin-top: auto">Population density, 2011</p>
    <p style="font-size: 17px; line-height: 1.5; color: var(--ink-2)">Persons per km² of census area</p>
    <div data-key style="zoom: 1.25; margin-top: -14px"></div>
    <ul data-hatched style="zoom: 1.25; margin-top: 10px; font-size: 13px; color: var(--ink-2)"></ul>
    <p style="font-size: 13.5px; line-height: 1.45; margin-top: 22px; color: var(--ink-3)">
      Figures: Census of India 2011. Map: DataMeet India (CC BY 2.5 IN),<br>
      Natural Earth, © OpenStreetMap contributors. Outlines approximate.</p>`;
  card.querySelector("[data-key]").append(key);
  card.querySelector("[data-hatched]").append(hatched.cloneNode(true));
  document.querySelector("main").append(card);
});
await pause(1200);
await page.screenshot({ path: file, captureBeyondViewport: false });
await browser.close();
console.log(`saved ${file}, ${Math.round(statSync(file).size / 1000)} kB`);
