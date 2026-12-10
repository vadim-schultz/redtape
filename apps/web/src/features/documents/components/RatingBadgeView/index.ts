// Transitional alias. DocumentCardHeader.tsx still imports RatingBadge from this path, and it sits outside the V4 touches. Delete this file when that importer moves to components/data-display/RatingBadge.
export {
  RatingBadge,
  type RatingBadgeProps,
} from "../../../../components/data-display/RatingBadge";
