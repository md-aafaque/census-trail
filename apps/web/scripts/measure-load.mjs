// Measure the explorer's first view against the UX budgets (map ready ≤ 3.5 s, LCP ≤ 2.5 s).
//
//   pnpm build && pnpm start -p 3418          (in one terminal: a production build)
//   pnpm measure http://localhost:3418/ 4g 5   (in another)
//
// Each run is a first visit: a new browser with an empty profile. One unmeasured load warms the
// server first. "Map ready" is when the explorer marks its first full view ([data-map="ready"]:
// shapes, colours and basemap drawn). Timings are from navigation start. The explorer's own
// User Timing marks (popmap:*) show where the time goes.
//
// Chrome is the installed one (CHROME_PATH to override), using the real GPU through ANGLE/D3D11
// on Windows (GPU_ANGLE to override). Network and CPU throttling are Chrome's, so this is a
// stand-in for a phone, not a phone.
import puppeteer from "puppeteer-core";

const [url = "http://localhost:3418/", profileName = "4g", runs = "5", w = "412", h = "915"] =
  process.argv.slice(2);

const PROFILES = {
  // 9 Mbps down, 1.5 Mbps up, 60 ms added to each request; CPU 4x slower.
  "4g": { latency: 60, down: 9e6 / 8, up: 1.5e6 / 8, cpu: 4 },
  // Lighthouse's mobile defaults: 150 ms, 1.6384 Mbps down, 750 Kbps up; CPU 4x slower.
  slow4g: { latency: 150, down: 1638.4e3 / 8, up: 750e3 / 8, cpu: 4 },
  // No throttling (this machine as it is).
  none: { latency: 0, down: -1, up: -1, cpu: 1 },
};
const profile = PROFILES[profileName];
if (!profile) {
  console.error(`Unknown profile ${profileName}; use one of ${Object.keys(PROFILES).join(", ")}`);
  process.exit(2);
}

const launch = () =>
  puppeteer.launch({
    executablePath:
      process.env.CHROME_PATH ?? "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: "new",
    args: [`--use-angle=${process.env.GPU_ANGLE ?? "d3d11"}`],
  });

{
  const browser = await launch();
  const page = await browser.newPage();
  await page.goto(url, { waitUntil: "networkidle0", timeout: 120_000 });
  await page.waitForSelector('[data-map="ready"]', { timeout: 120_000 });
  await browser.close();
}

const results = [];
for (let i = 0; i < Number(runs); i++) {
  const browser = await launch();
  const page = await browser.newPage();
  await page.setViewport({
    width: Number(w),
    height: Number(h),
    deviceScaleFactor: Number(w) < 1024 ? 2 : 1,
    isMobile: Number(w) < 1024,
    hasTouch: Number(w) < 1024,
  });
  const cdp = await page.createCDPSession();
  await cdp.send("Network.enable");
  await cdp.send("Network.setCacheDisabled", { cacheDisabled: true });
  await cdp.send("Network.emulateNetworkConditions", {
    offline: false,
    latency: profile.latency,
    downloadThroughput: profile.down,
    uploadThroughput: profile.up,
  });
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: profile.cpu });
  await page.evaluateOnNewDocument(() => {
    window.__lcp = 0;
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) window.__lcp = entry.startTime;
    }).observe({ type: "largest-contentful-paint", buffered: true });
  });
  await page.goto(url, { waitUntil: "domcontentloaded", timeout: 180_000 });
  await page.waitForSelector('[data-map="ready"]', { timeout: 180_000 });
  const ready = await page.evaluate(() => performance.now());
  const lcp = await page.evaluate(() => window.__lcp);
  const marks = await page.evaluate(() =>
    performance
      .getEntriesByType("mark")
      .filter((m) => m.name.startsWith("popmap:"))
      .map((m) => `${m.name.slice(7)} ${(m.startTime / 1000).toFixed(2)}`),
  );
  results.push({ ready, lcp });
  console.log(
    `run ${i + 1}: map ready ${(ready / 1000).toFixed(2)} s, LCP ${(lcp / 1000).toFixed(2)} s`,
  );
  console.log(`   ${marks.join(" | ")}`);
  await browser.close();
}

const median = (xs) => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)];
const s = (ms) => `${(ms / 1000).toFixed(2)} s`;
console.log(
  `${profileName}, ${w}×${h}, ${runs} first visits: median map ready ${s(median(results.map((r) => r.ready)))}, median LCP ${s(median(results.map((r) => r.lcp)))}`,
);
