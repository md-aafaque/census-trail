import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

describe("the picture for link previews", () => {
  const png = readFileSync(join(__dirname, "opengraph-image.png"));

  it("has the size that LinkedIn, WhatsApp and the others show uncropped", () => {
    expect(png.toString("latin1", 1, 4)).toBe("PNG");
    expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([1200, 630]);
  });

  it("is small enough to load in a chat", () => {
    expect(png.length).toBeLessThan(300_000);
  });
});
