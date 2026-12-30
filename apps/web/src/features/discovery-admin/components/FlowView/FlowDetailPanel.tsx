import { Stack, Text } from "@chakra-ui/react";

import SectionCard from "../../../../components/data-display/SectionCard";
import { useLocale } from "../../../../contexts/LocaleContext";
import type { FlowStage } from "../../types";
import { stageTasksGroup } from "../../utils/flowGroups";
import { flowStageLabel } from "../../utils/flowLabels";
import { flowStateDescriptionKey } from "../../utils/flowStates";
import MetricTable from "../coverage/MetricTable";
import FlowRecentFailures from "./FlowRecentFailures";
import FlowStateLabel from "./FlowStateLabel";
import { RunAge, RunFinished, RunStatus, StopReason } from "./FlowRunLines";

export interface FlowDetailPanelProps {
  stage: FlowStage | null;
}

/** The stage's task counts as one labelled row, or nothing for a queue stage that has none. */
function TaskCountsSection({ stage }: { stage: FlowStage }) {
  const context = useLocale();
  if (!stage.tasks) return null;
  return <MetricTable group={stageTasksGroup(stage, stage.tasks, context)} />;
}

/** The state, its description and the ready and failed counts of the stage. */
function StateAndQueueLines({ stage }: { stage: FlowStage }) {
  const { t } = useLocale();
  return (
    <>
      <FlowStateLabel state={stage.state} />
      <Text fontSize="sm">{t(flowStateDescriptionKey(stage.state))}</Text>
      <Text fontSize="sm">
        {t("discovery_admin.flow.ready", { count: stage.ready })}
      </Text>
      <Text fontSize="sm">
        {t("discovery_admin.flow.failed_24h", { count: stage.failed_24h })}
      </Text>
    </>
  );
}

/** The age, status, finish time and stop reason of the stage's last run. */
function LastRunLines({ stage }: { stage: FlowStage }) {
  return (
    <>
      <RunAge run={stage.last_run} />
      <RunStatus run={stage.last_run} />
      <RunFinished run={stage.last_run} />
      <StopReason run={stage.last_run} />
    </>
  );
}

/** The selected stage in full: its state, its queue numbers and its last run. */
export default function FlowDetailPanel({ stage }: FlowDetailPanelProps) {
  const { t } = useLocale();
  if (!stage) {
    return <Text color="muted">{t("discovery_admin.flow.detail_empty")}</Text>;
  }

  return (
    <SectionCard title={flowStageLabel(stage, t)}>
      <Stack gap={3}>
        <StateAndQueueLines stage={stage} />
        <LastRunLines stage={stage} />
        <TaskCountsSection stage={stage} />
        <FlowRecentFailures failures={stage.recent_failures} />
      </Stack>
    </SectionCard>
  );
}
