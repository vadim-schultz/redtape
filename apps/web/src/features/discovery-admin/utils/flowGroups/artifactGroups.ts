import {
  metricGroup,
  plain,
  sortedEntries,
  type MetricContext,
  type MetricGroup,
  type MetricRow,
} from "../../components/coverage/metricModel";
import type { DiscoveryArtifactCoverage } from "../../types";
import { formatBytes } from "../formatBytes";
import { translateOrRaw } from "../translateOrRaw";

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

/** The number of stored artifacts, summed over every kind. */
function storedFileCount(artifacts: DiscoveryArtifactCoverage): number {
  return Object.values(artifacts.by_kind).reduce(
    (sum, { count }) => sum + count,
    0,
  );
}

function storedTotalRow(
  artifacts: DiscoveryArtifactCoverage,
  context: MetricContext,
): MetricRow {
  return {
    key: "total",
    label: context.t("discovery_admin.artifacts.stored_total"),
    cells: [
      plain(storedFileCount(artifacts)),
      plain(formatBytes(artifacts.total_bytes, context.locale)),
    ],
  };
}

/** Stored artifacts per kind, and the total stored size. */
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
