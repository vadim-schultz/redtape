import type { CompletenessFlags } from "./types";

/** Each completeness flag with the locale key of its step name, in display order. */
export const FLAG_LABELS = [
  ["has_category", "candidates.flag_category"],
  ["has_edges", "candidates.flag_edges"],
  ["has_snapshot", "candidates.flag_snapshot"],
  ["has_screenshot", "candidates.flag_screenshot"],
] as const satisfies readonly (readonly [keyof CompletenessFlags, string])[];
