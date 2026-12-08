/**
 * Map images, drawn at the screen's pixel ratio: the patterns (design system, "Patterns"), the
 * no-figure hatch and the estimate dots in six-pixel tiles, and the marker beside town names.
 */
import { palette, type Theme } from "@/design/palette";

export type MapImageName = "hatch" | "dots-dark" | "dots-light" | "town";
export const MAP_IMAGES: MapImageName[] = ["hatch", "dots-dark", "dots-light", "town"];

const TILE = 6;

export interface MapImageData {
  width: number;
  height: number;
  data: Uint8Array;
}

const TOWN = 7;

export function drawMapImage(name: MapImageName, theme: Theme, ratio: number): MapImageData {
  const size = Math.round((name === "town" ? TOWN : TILE) * ratio);
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("Canvas 2D is not available");
  if (name === "town") {
    // A small ring: the label beside it names a town, not a district.
    const { ui } = palette[theme];
    ctx.beginPath();
    ctx.arc(size / 2, size / 2, 2.2 * ratio, 0, Math.PI * 2);
    ctx.fillStyle = ui.surface;
    ctx.fill();
    ctx.lineWidth = 1.3 * ratio;
    ctx.strokeStyle = ui.ink2;
    ctx.stroke();
  } else if (name === "hatch") {
    ctx.strokeStyle = palette[theme].map.hatch;
    ctx.lineWidth = ratio;
    // 45° lines that meet across tile edges, so the hatch tiles seamlessly.
    for (const offset of [-size, 0, size]) {
      ctx.beginPath();
      ctx.moveTo(offset, size);
      ctx.lineTo(offset + size, 0);
      ctx.stroke();
    }
  } else {
    ctx.fillStyle = name === "dots-dark" ? "rgba(31, 30, 27, 0.62)" : "rgba(255, 255, 255, 0.75)";
    for (const [x, y] of [
      [1.5, 1.5],
      [4.5, 4.5],
    ]) {
      ctx.beginPath();
      ctx.arc(x * ratio, y * ratio, 1.05 * ratio, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  const { data } = ctx.getImageData(0, 0, size, size);
  return { width: size, height: size, data: new Uint8Array(data.buffer.slice(0)) };
}
