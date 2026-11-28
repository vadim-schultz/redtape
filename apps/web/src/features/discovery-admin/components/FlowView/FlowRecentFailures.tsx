import type { FlowFailure } from "../../types";

export interface FlowRecentFailuresProps {
  failures: FlowFailure[];
}

/** The newest failed tasks of one stage, or a note when it has none. Placeholder until its green change. */
export default function FlowRecentFailures(_props: FlowRecentFailuresProps) {
  return null;
}
