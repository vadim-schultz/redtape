import {
  attentionCell,
  coverageText,
  countRows,
  labelledRows,
  metricGroup,
  plain,
  type MetricContext,
  type MetricGroup,
  type MetricRow,
} from "../../components/coverage/metricModel";
import type { DiscoveryFlowResponse, FlowCandidates } from "../../types";

/** The task figures of the flow: the status counts, the fetch attempts and the stale counters. */
export type QueueFigures = Pick<
  DiscoveryFlowResponse,
  "tasks" | "fetch_attempts_total" | "stale_claims" | "stale_runs"
>;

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
