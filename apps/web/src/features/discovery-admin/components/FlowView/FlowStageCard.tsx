import { Card, Stack, Text, chakra } from "@chakra-ui/react";

import { useLocale } from "../../../../contexts/LocaleContext";
import type { FlowStage } from "../../types";
import { flowStageLabel } from "../../utils/flowLabels";
import type { FlowCard } from "../../utils/flowModel";
import FlowAllotmentMeter from "./FlowAllotmentMeter";
import { RunAge, StopReason } from "./FlowRunLines";
import FlowStateLabel from "./FlowStateLabel";

export interface FlowStageCardProps {
  card: FlowCard;
  selected: boolean;
  onSelect: (id: string) => void;
}

/** The stage's total task count, shown only for a stage that has tasks. */
function TaskCount({ tasks }: { tasks: FlowStage["tasks"] }) {
  const { t } = useLocale();
  if (!tasks) return null;
  return (
    <Text fontSize="xs">
      {t("discovery_admin.flow.tasks", { count: tasks.total })}
    </Text>
  );
}

/** One stage: its name (the control that selects it), its state, its counts, its last run and its allotment. */
export default function FlowStageCard({
  card,
  selected,
  onSelect,
}: FlowStageCardProps) {
  const { t } = useLocale();
  const { stage, allotment } = card;

  return (
    <Card.Root
      as="article"
      size="sm"
      height="full"
      backgroundColor="surface"
      borderWidth="1px"
      borderColor="border"
      overflow="hidden"
    >
      <Stack gap={1} p={3}>
        <chakra.button
          type="button"
          aria-pressed={selected}
          onClick={() => onSelect(stage.id)}
          textAlign="start"
          fontWeight="semibold"
          fontSize="sm"
          cursor="pointer"
          bg="transparent"
          color="inherit"
          p={0}
        >
          {flowStageLabel(stage, t)}
        </chakra.button>
        <FlowStateLabel state={stage.state} />
        <Text fontSize="xs">
          {t("discovery_admin.flow.ready", { count: stage.ready })}
        </Text>
        <Text fontSize="xs">
          {t("discovery_admin.flow.failed_24h", { count: stage.failed_24h })}
        </Text>
        <TaskCount tasks={stage.tasks} />
        <RunAge run={stage.last_run} />
        <StopReason run={stage.last_run} />
        {allotment ? <FlowAllotmentMeter allotment={allotment} /> : null}
      </Stack>
    </Card.Root>
  );
}
