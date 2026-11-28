import { EMPTY_VALUE } from "../../../utils/emptyValue";
import { formatDateTime } from "../../../utils/format/formatDate";
import {
  attentionCell,
  coverageText,
  countRows,
  labelledRows,
  metricGroup,
  plain,
  sortedEntries,
  type MetricCell,
  type MetricContext,
  type MetricGroup,
  type MetricRow,
} from "../components/coverage/metricModel";
import type {
  DiscoveryArtifactCoverage,
  DiscoveryFlowResponse,
  DiscoveryRun,
  FlowCandidates,
  FlowStage,
  FlowTranslation,
} from "../types";
import { flowStageLabel } from "./flowLabels";
import { formatBytes } from "./formatBytes";
import { nearsStorageCap } from "./nearsStorageCap";
import { translateOrRaw } from "./translateOrRaw";

/** The task figures of the flow: the status counts, the fetch attempts and the stale counters. */
export type QueueFigures = Pick<
  DiscoveryFlowResponse,
  "tasks" | "fetch_attempts_total" | "stale_claims" | "stale_runs"
>;

/** A group whose headers are full translated strings, not coverage keys. */
function groupOf(
  key: string,
  title: string,
  headers: string[],
  rows: MetricRow[],
): MetricGroup {
  return { key, title, headers, rows, emptyText: "" };
}

/** The candidate totals and the emit-ready count. */
export function candidatesGroup(
  candidates: FlowCandidates,
  context: MetricContext,
): MetricGroup {
  return metricGroup(context, {
    key: "candidates",
    titleKey: "group_candidates",
    headerKeys: ["col_metric", "col_count"],
    rows: labelledRows(context, [
      ["candidates_total", candidates.total],
      ["candidates_staged", candidates.staged],
      ["candidates_emitted", candidates.emitted],
      ["candidate_mentions", candidates.mentions],
      ["emit_ready", candidates.emit_ready],
    ]),
  });
}

/** The catalogue total, then the catalogue rows per source. */
export function sourcesGroup(
  catalogueTotal: number,
  sources: Record<string, number>,
  context: MetricContext,
): MetricGroup {
  const total: MetricRow = {
    key: "catalogue_total",
    label: context.t("discovery_admin.catalogue.summary_total"),
    cells: [plain(catalogueTotal)],
  };
  return metricGroup(context, {
    key: "sources",
    titleKey: "group_sources",
    headerKeys: ["col_source", "col_count"],
    rows: [total, ...countRows(sources)],
  });
}

function queueRow(
  key: string,
  count: number,
  flagged: boolean,
  context: MetricContext,
): MetricRow {
  return {
    key,
    label: coverageText(context, key),
    cells: [flagged ? attentionCell(count, context) : plain(count)],
  };
}

/** The task status counts, fetch attempts and stale counters. Failures and stale work ask for attention. */
export function queueGroup(
  figures: QueueFigures,
  context: MetricContext,
): MetricGroup {
  const { tasks, fetch_attempts_total, stale_claims, stale_runs } = figures;
  const metrics: [key: string, count: number, flagged: boolean][] = [
    ["tasks_total", tasks.total, false],
    ["tasks_pending", tasks.pending, false],
    ["tasks_claimed", tasks.claimed, false],
    ["tasks_completed", tasks.completed, false],
    ["tasks_failed", tasks.failed, true],
    ["fetch_attempts", fetch_attempts_total, false],
    ["stale_claims", stale_claims, true],
    ["stale_runs", stale_runs, true],
  ];
  return metricGroup(context, {
    key: "queue",
    titleKey: "group_queue",
    headerKeys: ["col_metric", "col_count"],
    rows: metrics.map(([key, count, flagged]) =>
      queueRow(key, count, flagged, context),
    ),
  });
}

/** Failed task counts per catalogue source, or the no-failures note. */
export function failuresGroup(
  failures: Record<string, number>,
  context: MetricContext,
): MetricGroup {
  return metricGroup(context, {
    key: "failures",
    titleKey: "failures_by_source",
    headerKeys: ["col_source", "tasks_failed"],
    emptyKey: "no_failures",
    rows: countRows(failures),
  });
}

function kindRows(
  artifacts: DiscoveryArtifactCoverage,
  context: MetricContext,
): MetricRow[] {
  return sortedEntries(artifacts.by_kind).map(([kind, totals]) => ({
    key: kind,
    label: translateOrRaw(
      context.t,
      `discovery_admin.artifacts.kind_${kind}`,
      kind,
    ),
    cells: [
      plain(totals.count),
      plain(formatBytes(totals.bytes, context.locale)),
    ],
  }));
}

function storageCell(
  artifacts: DiscoveryArtifactCoverage,
  context: MetricContext,
): MetricCell {
  const text = context.t("discovery_admin.artifacts.stored_of_cap", {
    size: formatBytes(artifacts.total_bytes, context.locale),
    cap: formatBytes(artifacts.bytes_cap, context.locale),
  });
  if (!nearsStorageCap(artifacts.total_bytes, artifacts.bytes_cap)) {
    return plain(text);
  }
  const label = context.t("discovery_admin.artifacts.stored_nearly_full");
  return { text, badge: { label, palette: "orange" } };
}

function storedTotalRow(
  artifacts: DiscoveryArtifactCoverage,
  context: MetricContext,
): MetricRow {
  const count = Object.values(artifacts.by_kind).reduce(
    (sum, { count: kindCount }) => sum + kindCount,
    0,
  );
  return {
    key: "total",
    label: context.t("discovery_admin.artifacts.stored_total"),
    cells: [plain(count), storageCell(artifacts, context)],
  };
}

/** Stored artifacts per kind, and the total against the storage cap. */
export function artifactsGroup(
  artifacts: DiscoveryArtifactCoverage,
  context: MetricContext,
): MetricGroup {
  return metricGroup(context, {
    key: "artifacts",
    titleKey: "group_artifacts",
    headerKeys: ["col_artifact_kind", "col_files", "col_size"],
    rows: [...kindRows(artifacts, context), storedTotalRow(artifacts, context)],
  });
}

/** One row whose label is a flow key and whose value is a plain figure or word. */
function flowRow(
  key: string,
  label: string,
  value: string | number,
): MetricRow {
  return { key, label, cells: [plain(value)] };
}

/** The run's kind, status, start, finish, counts, remaining work, stop reason and error, one row each. */
function runRows(run: DiscoveryRun, context: MetricContext): MetricRow[] {
  const { t, locale } = context;
  const finished = run.finished_at
    ? formatDateTime(run.finished_at, locale)
    : EMPTY_VALUE;
  const status = translateOrRaw(
    t,
    `discovery_admin.flow.run_status.${run.status}`,
    run.status,
  );
  return [
    flowRow(
      "last_run_kind",
      t("discovery_admin.flow.run_label_kind"),
      run.kind,
    ),
    flowRow(
      "last_run_status",
      t("discovery_admin.flow.run_label_status"),
      status,
    ),
    flowRow(
      "last_run_started",
      t("discovery_admin.flow.run_label_started"),
      formatDateTime(run.started_at, locale),
    ),
    ...labelledRows(context, [
      ["last_run_finished", finished],
      ["last_run_claimed", run.claimed_count],
      ["last_run_completed", run.completed_count],
      ["last_run_failed", run.failed_count],
      ["last_run_skipped", run.skipped_count],
    ]),
    flowRow(
      "last_run_remaining",
      t("discovery_admin.flow.run_label_remaining"),
      run.remaining_count ?? EMPTY_VALUE,
    ),
    ...labelledRows(context, [
      ["last_run_stop", run.stop_reason ?? EMPTY_VALUE],
    ]),
    flowRow(
      "last_run_error",
      t("discovery_admin.flow.run_label_error"),
      run.error_detail ?? EMPTY_VALUE,
    ),
  ];
}

/** The newest successful run as labelled rows, or the no-run note when there is none. */
export function lastRunGroup(
  run: DiscoveryRun | null,
  context: MetricContext,
): MetricGroup {
  return metricGroup(context, {
    key: "last_run",
    titleKey: "group_last_run",
    headerKeys: ["col_metric", "col_value"],
    emptyKey: "no_successful_run",
    rows: run ? runRows(run, context) : [],
  });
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
