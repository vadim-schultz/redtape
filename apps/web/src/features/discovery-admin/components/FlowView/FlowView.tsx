import { Heading, Stack, Text } from "@chakra-ui/react";
import { useMemo, useState } from "react";

import { useLocale } from "../../../../contexts/LocaleContext";
import type { DiscoveryFlowResponse } from "../../types";
import { flowCards, flowLayout } from "../../utils/flowModel";
import FlowAllotmentStrip from "./FlowAllotmentStrip";
import FlowArtifacts from "./FlowArtifacts";
import FlowBoard from "./FlowBoard";
import FlowDetailPanel from "./FlowDetailPanel";
import FlowEdgeRows from "./FlowEdgeRows";
import FlowHeadroomCallout from "./FlowHeadroomCallout";
import FlowReadTime from "./FlowReadTime";
import FlowSummary from "./FlowSummary";
import FlowTranslation from "./FlowTranslation";

export interface FlowViewProps {
  flow: DiscoveryFlowResponse;
  /** When `flow` was read, in milliseconds since the epoch. */
  readAt: number;
}

/** The whole flow: the allotment strip, the unused-headroom callouts, the stages and the detail of the chosen one. */
export default function FlowView({ flow, readAt }: FlowViewProps) {
  const { t } = useLocale();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const cards = useMemo(() => flowCards(flow), [flow]);
  const layout = useMemo(() => flowLayout(flow), [flow]);

  if (flow.stages.length === 0) {
    return <Text>{t("discovery_admin.flow.empty")}</Text>;
  }
  if (!layout) {
    return <Text>{t("discovery_admin.flow.layout_error")}</Text>;
  }

  const selection = { selectedId, onSelect: setSelectedId };
  const selected = cards.find((card) => card.stage.id === selectedId) ?? null;

  return (
    <Stack gap={4}>
      <Heading as="h2" textStyle="sectionHeader">
        {t("discovery_admin.flow.title")}
      </Heading>
      <FlowReadTime readAt={readAt} />
      <FlowAllotmentStrip allotments={flow.allotments} />
      <FlowHeadroomCallout headroom={flow.unused_headroom} />
      <FlowSummary flow={flow} />
      <FlowArtifacts
        artifacts={flow.artifacts}
        lastRun={flow.last_successful_run}
      />
      <FlowTranslation translation={flow.translation} />
      <FlowBoard cards={cards} layout={layout} selection={selection} />
      <FlowEdgeRows edges={flow.edges} />
      <FlowDetailPanel card={selected} />
    </Stack>
  );
}
