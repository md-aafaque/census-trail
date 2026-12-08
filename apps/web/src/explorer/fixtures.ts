/**
 * Made-up units and values for the explorer's unit tests. Obviously fake ("zz", round numbers)
 * and never imported by the app.
 */
import type { Unit, ValuesDoc } from "./data";

export function fakeUnit(
  index: number,
  level: Unit["level"] = "district",
  extra: Partial<Unit> = {},
): Unit {
  return {
    id: `zz.fake.${level}.${String(index).padStart(3, "0")}`,
    level,
    name: `Fake ${level} ${index}`,
    parent: level === "district" ? "zz.fake.state.01" : null,
    stateCode: "01",
    areaKm2: 1000,
    areaKm2Published: 1000,
    areaRow: 40 + index,
    notes: [],
    ...extra,
  };
}

type Block = ValuesDoc["byRound"][string];

export function fakeDoc(
  varId: string,
  byRound: Record<number, Partial<Block> & { v: (number | null)[] }>,
  options: { derived?: boolean; method?: string | null; hasBase?: boolean } = {},
): ValuesDoc {
  const rounds = Object.keys(byRound)
    .map(Number)
    .sort((a, b) => a - b);
  return {
    var: varId,
    derived: options.derived ?? false,
    method: options.method ?? null,
    hasBase: options.hasBase ?? false,
    basisRule: null,
    rounds,
    byRound: Object.fromEntries(
      rounds.map((r) => [String(r), { class: "observed", ...byRound[r] }]),
    ),
  };
}
