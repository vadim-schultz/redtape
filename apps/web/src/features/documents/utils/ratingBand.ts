import { type BandCutoff, bandAt, clampUnit } from "./bandLookup";

/** Band of a rating, from the weakest to the strongest. */
export type RatingBand = "poor" | "weak" | "fair" | "good";

/** Chakra palette painted for each band. */
export const RATING_PALETTE: Record<
  RatingBand,
  "red" | "orange" | "yellow" | "green"
> = {
  poor: "red",
  weak: "orange",
  fair: "yellow",
  good: "green",
};

/** Upper limit of each band below the top one, weakest first. */
const RATING_CUTOFFS: readonly BandCutoff<RatingBand>[] = [
  [0.25, "poor"],
  [0.5, "weak"],
  [0.75, "fair"],
];

/** The band a rating falls in; non-finite input counts as 0, others are clamped to [0, 1]. */
export function ratingBand(rating: number): RatingBand {
  return bandAt(clampUnit(rating), RATING_CUTOFFS, "good");
}
