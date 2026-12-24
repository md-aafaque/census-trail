// Take the README's screenshots, in the installed Chrome. Run against a production build:
//
//   pnpm build && pnpm --filter web start -p 3418
//   pnpm --filter web screenshots http://localhost:3418
//
// They are saved in .github/images/. Retake them when the look of the site changes.
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer-core";

const base = (process.argv[2] ?? "http://localhost:3418").replace(/\/$/, "");
const folder = fileURLToPath(new URL("../../../.github/images/", import.meta.url));
const PUNE = "/?place=in.c2011.district.521";

// [file, path, width, height, colour scheme, button to press first]
const SHOTS = [
  ["density-2011.png", "/", 1440, 900, "light"],
  [
    "figure-source.png",
    PUNE,
    1440,
    900,
    "light",
    'button[aria-label="Where this number comes from"]',
  ],
  ["side-by-side.png", "/?compare=swipe&from=1951", 1440, 900, "light"],
  ["phone-dark.png", PUNE, 390, 844, "dark"],
];

mkdirSync(folder, { recursive: true });
const browser = await puppeteer.launch({
  executablePath:
    process.env.CHROME_PATH ?? "C:/Program Files/Google/Chrome/Application/chrome.exe",
  headless: "new",
  args: [`--use-angle=${process.env.GPU_ANGLE ?? "d3d11"}`],
});
for (const [file, path, width, height, scheme, press] of SHOTS) {
  const page = await browser.newPage();
  await page.setViewport({ width, height });
  await page.emulateMediaFeatures([{ name: "prefers-color-scheme", value: scheme }]);
  await page.goto(base + path, { waitUntil: "networkidle0" });
  await page.waitForSelector('[data-map="ready"]');
  if (press) await page.click(press);
  await new Promise((r) => setTimeout(r, 1500)); // labels fade in
  await page.screenshot({ path: join(folder, file), captureBeyondViewport: false });
  console.log(`saved ${file}`);
  await page.close();
}
await browser.close();
