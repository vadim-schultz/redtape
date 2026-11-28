import { SimpleGrid } from "@chakra-ui/react";

import { useLocale } from "../../../../contexts/LocaleContext";
import type { DiscoveryArtifactCoverage, DiscoveryRun } from "../../types";
import { artifactsGroup, lastRunGroup } from "../../utils/flowGroups";
import MetricGroupCard from "../coverage/MetricGroupCard";

export interface FlowArtifactsProps {
  artifacts: DiscoveryArtifactCoverage;
  /** The newest successful run, or `null` when no run has succeeded. */
  lastRun: DiscoveryRun | null;
}

/** The stored artifacts against the storage cap, beside the last successful run. */
export default function FlowArtifacts({
  artifacts,
  lastRun,
}: FlowArtifactsProps) {
  const context = useLocale();

  return (
    <SimpleGrid columns={{ base: 1, xl: 2 }} gap={4} alignItems="start">
      <MetricGroupCard group={artifactsGroup(artifacts, context)} />
      <MetricGroupCard group={lastRunGroup(lastRun, context)} />
    </SimpleGrid>
  );
}
