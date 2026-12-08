import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { observation, type Observation, type ValuesDoc } from "./data";

/**
 * The decoder contract: the same test vectors are checked against the pipeline's decoder
 * (pipeline/tests/test_india_web.py), so the two cannot drift apart.
 */
interface Contract {
  order: string[];
  doc: ValuesDoc;
  expected: (Omit<Observation, "basis"> & {
    unit: number;
    round: number;
    basis: number | null | "rule";
  })[];
  absent: [number, number][];
}

const contract = JSON.parse(
  readFileSync(new URL("../../../../contracts/india-web-values.json", import.meta.url), "utf8"),
) as Contract;

describe("observation() against the shared decoder contract", () => {
  it.each(contract.expected.map((e) => [`unit ${e.unit}, ${e.round}`, e] as const))(
    "%s",
    (_, e) => {
      const { unit, round, ...fields } = e;
      expect(observation(contract.doc, round, unit)).toEqual(fields);
    },
  );

  it.each(contract.absent)("unit %i in %i is absent", (unit, round) => {
    expect(observation(contract.doc, round, unit)).toEqual({
      value: null,
      status: "absent",
      valueClass: null,
      year: round,
      baseYear: null,
      flags: [],
      notes: [],
      method: null,
      basis: null,
    });
  });

  it("covers every unit in every round of the document, and one round it lacks", () => {
    const covered = new Set([
      ...contract.expected.map((e) => `${e.unit}|${e.round}`),
      ...contract.absent.map(([u, r]) => `${u}|${r}`),
    ]);
    for (const round of [...contract.doc.rounds, 1971]) {
      contract.order.forEach((_, unit) => expect(covered.has(`${unit}|${round}`)).toBe(true));
    }
  });
});
