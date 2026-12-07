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

/** The band a rating falls in; non-finite input counts as 0, others are clamped to [0, 1]. */
export function ratingBand(rating: number): RatingBand {
  const value = clampUnit(rating);
  if (value < 0.25) return "poor";
  if (value < 0.5) return "weak";
  if (value < 0.75) return "fair";
  return "good";
}
