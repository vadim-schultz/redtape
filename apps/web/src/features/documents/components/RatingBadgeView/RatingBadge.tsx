import type { CompletenessFlags } from "../../../../components/data-display/CompletenessChips/types";

export interface RatingBadgeProps {
  rating: number;
  flags: CompletenessFlags | null;
  similarity: number | null;
}

/** Skeleton for the red step: renders nothing until the green step. */
const RatingBadge: (props: RatingBadgeProps) => null = () => null;

export default RatingBadge;
