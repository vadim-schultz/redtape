import { EMPTY_VALUE } from "../../../../utils/emptyValue";
import { formatDateTime } from "../../../../utils/format/formatDate";
import {
  labelledRows,
  metricGroup,
  plain,
  type MetricContext,
  type MetricGroup,
  type MetricRow,
} from "../../components/coverage/metricModel";
import type { DiscoveryRun } from "../../types";
import { flowRunFinishedText, flowRunStatusLabel } from "../flowLabels";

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
  const finished = flowRunFinishedText(run.finished_at, locale);
  const status = flowRunStatusLabel(run.status, t);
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
