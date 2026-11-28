import {
  attentionCell,
  coverageText,
  plain,
  type MetricContext,
  type MetricGroup,
  type MetricRow,
} from "../../components/coverage/metricModel";
import type { FlowStage, FlowTranslation } from "../../types";
import { flowStageLabel } from "../flowLabels";

/** A group whose headers are full translated strings, not coverage keys. */
function groupOf(
  key: string,
  title: string,
  headers: string[],
  rows: MetricRow[],
): MetricGroup {
  return { key, title, headers, rows, emptyText: "" };
}

/** The stage's task counts in one row, labelled with the stage name. */
export function stageTasksGroup(
  stage: FlowStage,
  tasks: NonNullable<FlowStage["tasks"]>,
  context: MetricContext,
): MetricGroup {
  const { total, pending, claimed, completed, failed } = tasks;
  const row: MetricRow = {
    key: stage.id,
    label: flowStageLabel(stage, context.t),
    cells: [
      plain(total),
      plain(pending),
      plain(claimed),
      plain(completed),
      attentionCell(failed, context),
    ],
  };
  return groupOf(
    "stage_tasks",
    context.t("discovery_admin.flow.task_counts"),
    [
      context.t("discovery_admin.flow.col_stage"),
      coverageText(context, "col_total"),
      coverageText(context, "col_pending"),
      coverageText(context, "col_claimed"),
      coverageText(context, "col_done"),
      coverageText(context, "col_failed"),
    ],
    [row],
  );
}

/** The page-snapshot counts of each locale. */
export function snapshotGroup(
  translation: FlowTranslation,
  context: MetricContext,
): MetricGroup {
  const rows: MetricRow[] = translation.locales.map(({ locale, snapshot }) => ({
    key: locale,
    label: locale,
    cells: [
      plain(snapshot.translated),
      plain(snapshot.skipped),
      plain(snapshot.stale),
      plain(snapshot.pending),
      plain(snapshot.failed),
    ],
  }));
  return groupOf(
    "snapshots",
    context.t("discovery_admin.flow.snapshot_title"),
    [
      coverageText(context, "col_locale"),
      coverageText(context, "col_translated"),
      context.t("discovery_admin.flow.col_skipped"),
      coverageText(context, "col_stale"),
      coverageText(context, "col_pending"),
      coverageText(context, "col_failed"),
    ],
    rows,
  );
}
