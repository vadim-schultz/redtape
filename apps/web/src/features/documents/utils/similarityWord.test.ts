import { describe, expect, it } from "vitest";

import { similarityWord } from "./similarityWord";

describe("similarityWord", () => {
  it.each([
    [0, "weak"],
    [0.1, "weak"],
    [0.5, "fair"],
    [0.9, "strong"],
  ] as const)("similarityWord · %s is %s", (similarity, word) => {
    expect(similarityWord(similarity)).toBe(word);
  });

  it.each([
    [0.4, "fair"],
    [0.7, "strong"],
  ] as const)(
    "similarityWord · the edge %s goes up a word to %s",
    (similarity, word) => {
      expect(similarityWord(similarity)).toBe(word);
    },
  );

  it("similarityWord · a null similarity has no word", () => {
    expect(similarityWord(null)).toBeNull();
  });

  it.each([
    [Number.NaN, "weak"],
    [Number.POSITIVE_INFINITY, "weak"],
    [Number.NEGATIVE_INFINITY, "weak"],
    [-1, "weak"],
    [1.7, "strong"],
  ] as const)(
    "similarityWord · non-finite and out-of-range input is clamped: %s gives %s",
    (similarity, word) => {
      expect(similarityWord(similarity)).toBe(word);
    },
  );
});
