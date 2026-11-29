import {
  metricGroup,
  plain,
  sortedEntries,
  type MetricCell,
  type MetricContext,
  type MetricGroup,
  type MetricRow,
} from "../../components/coverage/metricModel";
import type { DiscoveryArtifactCoverage } from "../../types";
import { formatBytes } from "../formatBytes";
import { nearsStorageCap } from "../nearsStorageCap";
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
