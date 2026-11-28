import { screen, within } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import type { FlowFailure } from "../../types";
import FlowRecentFailures from "./FlowRecentFailures";

beforeEach(() => window.localStorage.setItem("locale", "en"));

const failures: FlowFailure[] = [
  {
    id: "task-1",
    kind: "llm_extract",
    source: "govdata",
    target_url: "https://portal.example.org/a",
    attempt_count: 3,
    result_note: "login_wall",
    updated_at: "2026-11-19T10:00:00Z",
  },
  {
    id: "task-2",
    kind: "llm_extract",
    source: "pvog",
    target_url: "https://portal.example.org/b",
    attempt_count: 1,
    result_note: null,
    updated_at: "2026-11-19T09:00:00Z",
  },
];

it("FlowRecentFailures lists each failed task with its target, its attempts and its result note", () => {
  renderWithProviders(<FlowRecentFailures failures={failures} />);

  const list = screen.getByRole("list");
  expect(
    within(list).getByText("https://portal.example.org/a"),
  ).toBeVisible();
  expect(within(list).getByText("Attempts: 3")).toBeVisible();
  expect(within(list).getByText("Login wall")).toBeVisible();
  expect(within(list).getByText("https://portal.example.org/b")).toBeVisible();
});

it("FlowRecentFailures shows the no-failures note and no list for a stage with none", () => {
  renderWithProviders(<FlowRecentFailures failures={[]} />);

  expect(screen.getByText("No failed tasks.")).toBeVisible();
  expect(screen.queryByRole("list")).not.toBeInTheDocument();
});

it("each failure names its task kind and source, and when it was last updated", () => {
  renderWithProviders(<FlowRecentFailures failures={failures} />);

  const list = screen.getByRole("list");
  expect(within(list).getByText("llm_extract from govdata")).toBeVisible();
  expect(within(list).getByText("llm_extract from pvog")).toBeVisible();
  expect(within(list).getAllByText(/^Updated: \S/)).toHaveLength(2);
});

it("a failure list that is empty shows no failure details", () => {
  renderWithProviders(<FlowRecentFailures failures={[]} />);

  expect(screen.queryByText(/^Updated:/)).not.toBeInTheDocument();
});
