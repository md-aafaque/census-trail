/**
 * Number formatting for the explorer. Digit grouping follows the reader's locale (ADR-0013):
 * en-IN gives 1,21,08,54,977, en-US gives 1,210,854,977. Negative numbers use the true minus sign.
 */

const MINUS = "−";

function locale(): string | undefined {
  return typeof navigator === "undefined" ? undefined : navigator.language;
}

const cache = new Map<string, Intl.NumberFormat>();

function formatter(min: number, max: number, loc = locale()): Intl.NumberFormat {
  const key = `${loc}|${min}|${max}`;
  let f = cache.get(key);
  if (!f) {
    f = new Intl.NumberFormat(loc, { minimumFractionDigits: min, maximumFractionDigits: max });
    cache.set(key, f);
  }
  return f;
}

function withMinus(text: string): string {
  return text.replace(/^-/, MINUS).replace(/-/g, MINUS);
}

/**
 * A number with a fixed count of decimals, grouped for the reader's locale. A value that rounds
 * to zero is shown as zero, never "−0.0".
 */
export function formatNumber(value: number, decimals = 0, loc?: string): string {
  const shown = Number(value.toFixed(decimals)) === 0 ? 0 : value;
  return withMinus(formatter(decimals, decimals, loc ?? locale()).format(shown));
}

/** Density: whole persons per km², or one decimal below 10. */
export function formatDensity(value: number, loc?: string): string {
  return formatNumber(value, value < 10 ? 1 : 0, loc);
}

/** A signed percentage with one decimal: +41.3%, −0.3%, 0.0%. */
export function formatSignedPercent(value: number, decimals = 1, loc?: string): string {
  const rounded = Number(value.toFixed(decimals));
  const sign = rounded > 0 ? "+" : "";
  return `${sign}${formatNumber(rounded, decimals, loc)}%`;
}

/** A value of a dataset variable, rounded for display (provenance shows it unrounded). */
export function formatVar(varId: string, value: number, loc?: string): string {
  if (varId === "density.persons_per_km2") return formatDensity(value, loc);
  if (varId === "growth.pct") return formatSignedPercent(value, 1, loc);
  if (varId === "growth.annual_pct" || varId === "change.persons_annual_pct") {
    return formatSignedPercent(value, 2, loc);
  }
  if (varId === "change.sex_ratio_per_decade") {
    return `${value > 0 ? "+" : ""}${formatNumber(Number(value.toFixed(1)), 1, loc)}`;
  }
  return formatNumber(value, 0, loc);
}

/** Spreadsheet rows are shown as readers see them in the file: no grouping. */
export function formatRow(row: number): string {
  return String(row);
}
