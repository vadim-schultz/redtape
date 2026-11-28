import type { DiscoveryArtifactCoverage, DiscoveryRun } from "../../types";

export interface FlowArtifactsProps {
  artifacts: DiscoveryArtifactCoverage;
  /** The newest successful run, or `null` when no run has succeeded. */
  lastRun: DiscoveryRun | null;
}

/** Stored artifacts against the storage cap, and the last successful run. Placeholder until its green change. */
export default function FlowArtifacts(_props: FlowArtifactsProps) {
  return null;
}
