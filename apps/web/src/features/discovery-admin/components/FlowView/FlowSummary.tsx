import { SimpleGrid } from "@chakra-ui/react";

import { useLocale } from "../../../../contexts/LocaleContext";
import type { DiscoveryFlowResponse } from "../../types";
import {
  candidatesGroup,
  failuresGroup,
  queueGroup,
  sourcesGroup,
} from "../../utils/flowGroups";
import { llmGroup } from "../coverage/contentGroups";
import MetricGroupCard from "../coverage/MetricGroupCard";

export interface FlowSummaryProps {
  flow: DiscoveryFlowResponse;
}

/** The flow totals as five cards: candidates, catalogue sources, the task queue, LLM outcomes and failures. */
export default function FlowSummary({ flow }: FlowSummaryProps) {
  const context = useLocale();
  const groups = [
    candidatesGroup(flow.candidates, context),
    sourcesGroup(flow.catalogue.total, flow.sources, context),
    queueGroup(flow, context),
    llmGroup(flow.llm_outcomes, context),
    failuresGroup(flow.failures_by_source, context),
  ];

  return (
    <SimpleGrid columns={{ base: 1, xl: 2 }} gap={4} alignItems="start">
      {groups.map((group) => (
        <MetricGroupCard key={group.key} group={group} />
      ))}
    </SimpleGrid>
  );
}
