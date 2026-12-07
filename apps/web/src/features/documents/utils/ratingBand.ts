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

function clampUnit(rating: number): number {
  if (!Number.isFinite(rating)) return 0;
  return Math.min(1, Math.max(0, rating));
}

/** A band and the rating below which a rating takes it. */
type RatingCutoff = readonly [limit: number, band: RatingBand];

/** Upper limit of each band below the top one, weakest first. */
const RATING_CUTOFFS: readonly RatingCutoff[] = [
  [0.25, "poor"],
  [0.5, "weak"],
  [0.75, "fair"],
];

/** The band a rating falls in; non-finite input counts as 0, others are clamped to [0, 1]. */
export function ratingBand(rating: number): RatingBand {
  const value = clampUnit(rating);
  const cutoff = RATING_CUTOFFS.find(([limit]) => value < limit);
  return cutoff?.[1] ?? "good";
}
