/** A band and the limit below which a value takes it. */
export type BandCutoff<Band extends string> = readonly [
  limit: number,
  band: Band,
];

/** The band of the first cut-off whose limit is above `value`, or `top` when none is. */
export function bandAt<Band extends string>(
  value: number,
  cutoffs: readonly BandCutoff<Band>[],
  top: Band,
): Band {
  return cutoffs.find(([limit]) => value < limit)?.[1] ?? top;
}

/** Clamp `value` to [0, 1]; non-finite input counts as 0. */
export function clampUnit(value: number): number {
  if (!Number.isFinite(value)) return 0;
  return Math.min(1, Math.max(0, value));
}
