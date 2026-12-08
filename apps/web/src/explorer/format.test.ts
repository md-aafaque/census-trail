import { describe, expect, it } from "vitest";
import { formatDensity, formatNumber, formatSignedPercent, formatVar } from "./format";

describe("digit grouping follows the reader's locale (ADR-0013)", () => {
  it("groups in lakhs and crores for en-IN", () => {
    expect(formatNumber(1210854977, 0, "en-IN")).toBe("1,21,08,54,977");
  });

  it("groups in thousands for en-US and en-GB", () => {
    expect(formatNumber(1210854977, 0, "en-US")).toBe("1,210,854,977");
    expect(formatNumber(1210854977, 0, "en-GB")).toBe("1,210,854,977");
  });

  it("keeps the requested decimals", () => {
    expect(formatNumber(1179, 2, "en-IN")).toBe("1,179.00");
  });
});

describe("signs", () => {
  it("uses the true minus sign", () => {
    expect(formatNumber(-12.5, 1, "en-US")).toBe("−12.5");
    expect(formatSignedPercent(-0.3, 1, "en-US")).toBe("−0.3%");
  });

  it("marks growth with a plus sign", () => {
    expect(formatSignedPercent(41.27, 1, "en-US")).toBe("+41.3%");
  });

  it("shows a change that rounds to zero without a sign", () => {
    expect(formatSignedPercent(-0.04, 1, "en-US")).toBe("0.0%");
    expect(formatSignedPercent(0.04, 1, "en-US")).toBe("0.0%");
    expect(formatNumber(-0.4, 0, "en-US")).toBe("0");
  });
});

describe("each variable's display rounding", () => {
  it("shows density as whole persons, with one decimal below 10", () => {
    expect(formatDensity(3970.86, "en-US")).toBe("3,971");
    expect(formatDensity(2.84, "en-US")).toBe("2.8");
  });

  it("rounds per-census growth to one decimal and per-year growth to two", () => {
    expect(formatVar("growth.pct", 17.646, "en-US")).toBe("+17.6%");
    expect(formatVar("growth.annual_pct", 1.6382, "en-US")).toBe("+1.64%");
  });

  it("shows counts and the sex ratio as whole numbers", () => {
    expect(formatVar("pop.persons", 4681645, "en-IN")).toBe("46,81,645");
    expect(formatVar("sex_ratio.females_per_1000_males", 880.6, "en-US")).toBe("881");
  });
});
