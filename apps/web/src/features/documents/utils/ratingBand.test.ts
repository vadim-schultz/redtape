import { describe, expect, it } from "vitest";

import { RATING_PALETTE, ratingBand } from "./ratingBand";

describe("ratingBand", () => {
  it.each([
    [0.1, "poor", "red"],
    [0.3, "weak", "orange"],
    [0.6, "fair", "yellow"],
    [0.9, "good", "green"],
  ] as const)("ratingBand · %s is %s, painted %s", (rating, band, color) => {
    expect(ratingBand(rating)).toBe(band);
    expect(RATING_PALETTE[band]).toBe(color);
  });

  it.each([
    [0.25, "weak"],
    [0.5, "fair"],
    [0.75, "good"],
  ] as const)(
    "ratingBand · the edge %s goes up a band to %s",
    (rating, band) => {
      expect(ratingBand(rating)).toBe(band);
    },
  );

  it.each([
    [Number.NaN, "poor"],
    [Number.POSITIVE_INFINITY, "poor"],
    [Number.NEGATIVE_INFINITY, "poor"],
    [-1, "poor"],
    [1.7, "good"],
  ] as const)(
    "ratingBand · non-finite and out-of-range input is clamped: %s gives %s",
    (rating, band) => {
      expect(ratingBand(rating)).toBe(band);
    },
  );
});
