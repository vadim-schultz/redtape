import { screen, within } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import type { DiscoveryArtifactCoverage, DiscoveryRun } from "../../types";
import FlowArtifacts from "./FlowArtifacts";

beforeEach(() => window.localStorage.setItem("locale", "en"));

const artifacts: DiscoveryArtifactCoverage = {
  by_kind: {
    html_snapshot: { count: 3, bytes: 2048 },
    screenshot: { count: 5, bytes: 4096 },
  },
  total_bytes: 6144,
  bytes_cap: 8589934592,
};

const run: DiscoveryRun = {
  id: "run-1",
  kind: "worker_drain",
  status: "succeeded",
  started_at: "2026-11-19T10:00:00Z",
  finished_at: "2026-11-19T10:05:00Z",
  claimed_count: 12,
  completed_count: 11,
  failed_count: 1,
  skipped_count: 0,
  remaining_count: null,
  stop_reason: "queue_empty",
  error_detail: null,
};

it("FlowArtifacts shows the stored artifacts per kind against the cap and the last successful run", () => {
  renderWithProviders(<FlowArtifacts artifacts={artifacts} lastRun={run} />);

  expect(
    screen.getByRole("table", { name: "Artifact storage" }),
  ).toHaveTextContent("HTML snapshots");
  expect(
    screen.getByRole("table", { name: "Artifact storage" }),
  ).toHaveTextContent("Total stored8");
  expect(
    screen.getByRole("table", { name: "Last successful run" }),
  ).toHaveTextContent("Claimed12");
});

/** The storage cap of an older API. The table must ignore it. */
const LEGACY_CAP = { bytes_cap: 8589934592 };

it("the total row shows the stored size alone", () => {
  renderWithProviders(<FlowArtifacts artifacts={artifacts} lastRun={null} />);

  const table = screen.getByRole("table", { name: "Artifact storage" });
  expect(
    within(table).getByRole("row", { name: /Total stored/ }),
  ).toHaveTextContent(/^Total stored86 KB$/);
});

it("a full store with a legacy cap draws no badge and no cap", () => {
  const full = { ...artifacts, total_bytes: 8 * 1024 ** 3, ...LEGACY_CAP };
  renderWithProviders(<FlowArtifacts artifacts={full} lastRun={null} />);

  const table = screen.getByRole("table", { name: "Artifact storage" });
  expect(table).not.toHaveTextContent("Nearly full");
  expect(table).not.toHaveTextContent("of 8 GB");
});

it("FlowArtifacts shows the no-run text for a null last run, and no date", () => {
  renderWithProviders(<FlowArtifacts artifacts={artifacts} lastRun={null} />);

  expect(screen.getByText("No successful run recorded yet.")).toBeVisible();
  expect(screen.queryByText(/2026/)).not.toBeInTheDocument();
  expect(screen.queryByText("Finished")).not.toBeInTheDocument();
});

it("the last successful run names its kind, its status, its remaining work and its error", () => {
  renderWithProviders(
    <FlowArtifacts
      artifacts={artifacts}
      lastRun={{ ...run, remaining_count: 3, error_detail: "timeout" }}
    />,
  );

  const table = screen.getByRole("table", { name: "Last successful run" });
  expect(table).toHaveTextContent("Kindworker_drain");
  expect(table).toHaveTextContent("StatusSucceeded");
  expect(table).toHaveTextContent("Remaining3");
  expect(table).toHaveTextContent("Errortimeout");
});

it("a last successful run without an error shows the empty value for the error", () => {
  renderWithProviders(<FlowArtifacts artifacts={artifacts} lastRun={run} />);

  const table = screen.getByRole("table", { name: "Last successful run" });
  expect(within(table).getByRole("row", { name: /^Error/ })).toHaveTextContent(
    "—",
  );
});
