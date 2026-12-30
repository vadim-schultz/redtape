import { Box, Stack } from "@chakra-ui/react";

import { useLocale } from "../../../../contexts/LocaleContext";
import type { FlowStage } from "../../types";
import FlowStageCard from "./FlowStageCard";
import type { FlowSelection } from "./flowSelection";

export interface FlowListProps {
  stages: FlowStage[];
  selection: FlowSelection;
}

/** The stages as one column in topological order, for a narrow screen. Each item is the card the graph shows. */
export default function FlowList({ stages, selection }: FlowListProps) {
  const { t } = useLocale();

  return (
    <Stack
      as="ol"
      gap={3}
      m={0}
      p={0}
      listStyleType="none"
      aria-label={t("discovery_admin.flow.list_label")}
    >
      {stages.map((stage) => (
        <Box as="li" key={stage.id}>
          <FlowStageCard
            stage={stage}
            selected={selection.selectedId === stage.id}
            onSelect={selection.onSelect}
          />
        </Box>
      ))}
    </Stack>
  );
}
