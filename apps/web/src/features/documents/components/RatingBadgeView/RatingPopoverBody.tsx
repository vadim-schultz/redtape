import type { CompletenessFlags } from "../../../../components/data-display/CompletenessChips/types";

export interface RatingPopoverBodyProps {
  flags: CompletenessFlags | null;
  similarity: number | null;
}

/** Skeleton for the red step: renders nothing until the green step. */
const RatingPopoverBody: (props: RatingPopoverBodyProps) => null = () => null;

export default RatingPopoverBody;
