import { screen } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import type { DiscoveryFlowResponse } from "../../types";
import FlowSummary from "./FlowSummary";
import { flowFixture } from "./flowFixture";

beforeEach(() => window.localStorage.setItem("locale", "en"));

/** The fixture with distinct totals, so each figure has a value the test can find. */
function totalsFlow(): DiscoveryFlowResponse {
  return {
    ...flowFixture(),
    catalogue: {
      total: 310,
      by_source: { govdata: 200, pvog: 110 },
      by_pipeline_stage: { T0: 310 },
    },
    candidates: {
      total: 42,
      staged: 30,
      emitted: 12,
      mentions: 88,
      emit_ready: 5,
    },
    sources: { govdata: 200, pvog: 110 },
    tasks: {
      total: 1200,
      pending: 800,
      claimed: 10,
      completed: 370,
      failed: 20,
    },
    llm_outcomes: {
      extracted: 7,
      no_documents: 3,
      login_wall: 2,
      no_content: 1,
    },
    fetch_attempts_total: 555,
    stale_claims: 4,
    stale_runs: 1,
    failures_by_source: { govdata: 20 },
  };
}

it("FlowSummary renders the totals of the catalogue, the candidates, the tasks and the LLM outcomes", () => {
  renderWithProviders(<FlowSummary flow={totalsFlow()} />);

  expect(
    screen.getByRole("table", { name: "Catalogue rows by source" }),
  ).toHaveTextContent("310");
  expect(
    screen.getByRole("table", { name: "Document candidates" }),
  ).toHaveTextContent("42");
  expect(screen.getByRole("table", { name: "Task queue" })).toHaveTextContent(
    "1200",
  );
  expect(
    screen.getByRole("table", { name: "Extraction outcomes" }),
  ).toHaveTextContent("Extracted7");
});

it("FlowSummary shows the no-failures note when no task failed", () => {
  renderWithProviders(
    <FlowSummary flow={{ ...totalsFlow(), failures_by_source: {} }} />,
  );

  expect(screen.getByText("No failed tasks.")).toBeVisible();
});
