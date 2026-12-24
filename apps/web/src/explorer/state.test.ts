import { describe, expect, it } from "vitest";
import { DEFAULT_STATE, parseState, serializeState, type ViewState } from "./state";

describe("URL state (F-11)", () => {
  it("opens on density in 2011, on the map, with nothing selected", () => {
    expect(parseState("")).toEqual(DEFAULT_STATE);
    expect(DEFAULT_STATE).toEqual({
      layer: "density",
      round: 2011,
      growth: "interval",
      place: null,
      view: "map",
      between: false,
      pins: [],
      compare: null,
      from: 1951,
    });
  });

  it("reads every field", () => {
    expect(
      parseState("?layer=growth&year=1991&growth=annual&place=in.c2011.district.140&view=table"),
    ).toEqual({
      layer: "growth",
      round: 1991,
      growth: "annual",
      place: "in.c2011.district.140",
      view: "table",
      between: false,
      pins: [],
      compare: null,
      from: 1951,
    });
  });

  it("ignores values it does not know instead of guessing", () => {
    expect(
      parseState("?layer=religion&year=1795&growth=monthly&place=../../etc&view=globe"),
    ).toEqual(DEFAULT_STATE);
    expect(parseState("?year=2021").round).toBe(2011);
  });

  it("snaps a year between censuses to the nearest census unless every year is on", () => {
    expect(parseState("?year=1987").round).toBe(1991);
    expect(parseState("?year=1987&between=1")).toMatchObject({ round: 1987, between: true });
    expect(serializeState({ ...DEFAULT_STATE, round: 1987, between: true })).toBe(
      "?year=1987&between=1",
    );
    expect(parseState("?place=in.c2011.district.1400").place).toBeNull();
  });

  it("ignores the border setting that older links could carry", () => {
    expect(parseState("?borders=control")).toEqual(DEFAULT_STATE);
    expect(serializeState(parseState("?year=1941&borders=control"))).toBe("?year=1941");
  });

  it("leaves defaults out of links, so they stay short", () => {
    expect(serializeState(DEFAULT_STATE)).toBe("");
    expect(serializeState({ ...DEFAULT_STATE, round: 1941 })).toBe("?year=1941");
  });

  it("keeps up to four distinct pinned places", () => {
    expect(
      parseState(
        "?pins=in.c2011.district.001,in.c2011.district.001,bad,in.c2011.district.002,in.c2011.district.003,in.c2011.district.004,in.c2011.district.005",
      ).pins,
    ).toEqual([
      "in.c2011.district.001",
      "in.c2011.district.002",
      "in.c2011.district.003",
      "in.c2011.district.004",
    ]);
  });

  it("round-trips every state through the URL", () => {
    const states: ViewState[] = [
      DEFAULT_STATE,
      {
        layer: "population",
        round: 1901,
        growth: "interval",
        place: "in.c2011.state.09",
        view: "map",
        between: false,
        pins: [],
        compare: null,
        from: 1901,
      },
      {
        layer: "growth",
        round: 1951,
        growth: "annual",
        place: "in.c2011.district.001",
        view: "table",
        between: false,
        pins: [],
        compare: null,
        from: 1901,
      },
      {
        layer: "sexratio",
        round: 2001,
        growth: "interval",
        place: "in.c2011.country.00",
        view: "map",
        between: false,
        pins: [],
        compare: null,
        from: 1951,
      },
    ];
    for (const s of states) expect(parseState(serializeState(s))).toEqual(s);
  });
});
