import { describe, expect, it } from "vitest";

import { bandAt, clampUnit, type BandCutoff } from "./bandLookup";

const CUTOFFS: readonly BandCutoff<"low" | "mid">[] = [
  [0.2, "low"],
  [0.5, "mid"],
];

describe("bandAt", () => {
  it.each([
    [0, "low"],
    [0.19, "low"],
    [0.2, "mid"],
    [0.49, "mid"],
    [0.5, "high"],
    [1, "high"],
  ] as const)("bandLookup · %s is %s", (value, band) => {
    expect(bandAt(value, CUTOFFS, "high")).toBe(band);
  });
});

describe("clampUnit", () => {
  it.each([
    [Number.NaN, 0],
    [Number.POSITIVE_INFINITY, 0],
    [Number.NEGATIVE_INFINITY, 0],
    [-1, 0],
    [0.3, 0.3],
    [1.7, 1],
  ] as const)("bandLookup · clampUnit(%s) is %s", (value, clamped) => {
    expect(clampUnit(value)).toBe(clamped);
  });
});
