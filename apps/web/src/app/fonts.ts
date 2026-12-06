import localFont from "next/font/local";

/**
 * Interface, labels and every number. The default figures are tabular, so columns line up; large
 * standalone figures switch to proportional figures with `proportional-nums`.
 */
export const notoSans = localFont({
  src: "../fonts/noto-sans-latin-wght400-700.woff2",
  weight: "400 700",
  variable: "--font-noto-sans",
  display: "swap",
  fallback: ["system-ui", "sans-serif"],
});

/** Titles and place names only. Numbers are never set in the serif. */
export const sourceSerif = localFont({
  src: "../fonts/source-serif-4-latin-opsz32-wght400-700.woff2",
  weight: "400 700",
  variable: "--font-source-serif",
  display: "swap",
  fallback: ["Georgia", "serif"],
  adjustFontFallback: "Times New Roman",
});
