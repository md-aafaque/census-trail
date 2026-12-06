/**
 * Colour maths used to check the design tokens: sRGB, OKLab/OKLCH, simulated colour-vision
 * deficiency and WCAG 2 contrast. Nothing here runs in the explorer at render time.
 */

/** sRGB channels in 0..1. */
export type Rgb = readonly [number, number, number];

/** Simulated colour-vision deficiency, at full severity. */
export type Deficiency = "protan" | "deutan" | "tritan";

const HEX = /^#[0-9a-f]{6}$/;

export function hexToRgb(hex: string): Rgb {
  if (!HEX.test(hex)) throw new Error(`Expected a lowercase #rrggbb colour, got "${hex}"`);
  return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255) as unknown as Rgb;
}

export function srgbToLinear(c: number): number {
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

function linearRgb(hex: string): Rgb {
  const [r, g, b] = hexToRgb(hex);
  return [srgbToLinear(r), srgbToLinear(g), srgbToLinear(b)];
}

/**
 * Machado, Oliveira & Fernandes (2009), "A physiologically-based model for simulation of
 * color vision deficiency", IEEE TVCG 15(6). Matrices for severity 1.0, applied to linear RGB.
 */
const MACHADO_2009: Record<Deficiency, readonly (readonly number[])[]> = {
  protan: [
    [0.152286, 1.052583, -0.204868],
    [0.114503, 0.786281, 0.099216],
    [-0.003882, -0.048116, 1.051998],
  ],
  deutan: [
    [0.367322, 0.860646, -0.227968],
    [0.280085, 0.672501, 0.047413],
    [-0.01182, 0.04294, 0.968881],
  ],
  tritan: [
    [1.255528, -0.076749, -0.178779],
    [-0.078411, 0.930809, 0.147602],
    [0.004733, 0.691367, 0.3039],
  ],
};

function clamp01(x: number): number {
  return Math.min(1, Math.max(0, x));
}

function simulate(rgb: Rgb, deficiency?: Deficiency): Rgb {
  if (!deficiency) return rgb;
  const m = MACHADO_2009[deficiency];
  return m.map((row) =>
    clamp01(row[0] * rgb[0] + row[1] * rgb[1] + row[2] * rgb[2]),
  ) as unknown as Rgb;
}

/** OKLab (Ottosson 2020) from linear sRGB. Returns [L, a, b]. */
function linearToOklab([r, g, b]: Rgb): [number, number, number] {
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}

export function oklab(hex: string, deficiency?: Deficiency): [number, number, number] {
  return linearToOklab(simulate(linearRgb(hex), deficiency));
}

/** OKLCH: lightness 0..1, chroma, hue in degrees. */
export function oklch(hex: string): { l: number; c: number; h: number } {
  const [l, a, b] = oklab(hex);
  return { l, c: Math.hypot(a, b), h: ((Math.atan2(b, a) * 180) / Math.PI + 360) % 360 };
}

/** Euclidean distance in OKLab, multiplied by 100, optionally under simulated deficiency. */
export function deltaE(a: string, b: string, deficiency?: Deficiency): number {
  const p = oklab(a, deficiency);
  const q = oklab(b, deficiency);
  return 100 * Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
}

export function relativeLuminance(hex: string): number {
  const [r, g, b] = linearRgb(hex);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG 2 contrast ratio, 1..21. */
export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [relativeLuminance(a), relativeLuminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

export function hexToRgb255(hex: string): [number, number, number] {
  const [r, g, b] = hexToRgb(hex);
  return [Math.round(r * 255), Math.round(g * 255), Math.round(b * 255)];
}
