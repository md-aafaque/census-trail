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
    });
  });

  it("ignores values it does not know instead of guessing", () => {
    expect(
      parseState("?layer=religion&year=1995&growth=monthly&place=../../etc&view=globe"),
    ).toEqual(DEFAULT_STATE);
    expect(parseState("?year=2021").round).toBe(2011);
    expect(parseState("?place=in.c2011.district.1400").place).toBeNull();
  });

  it("leaves defaults out of links, so they stay short", () => {
    expect(serializeState(DEFAULT_STATE)).toBe("");
    expect(serializeState({ ...DEFAULT_STATE, round: 1941 })).toBe("?year=1941");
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
      },
      {
        layer: "growth",
        round: 1951,
        growth: "annual",
        place: "in.c2011.district.001",
        view: "table",
      },
      {
        layer: "sexratio",
        round: 2001,
        growth: "interval",
        place: "in.c2011.country.00",
        view: "map",
      },
    ];
    for (const s of states) expect(parseState(serializeState(s))).toEqual(s);
  });
});
