import { screen, within } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import FlowEdgeRows from "./FlowEdgeRows";
import { flowFixture } from "./flowFixture";

beforeEach(() => window.localStorage.setItem("locale", "en"));

it("FlowEdgeRows lists each edge with the tasks it created in 24 h and marks manual edges", () => {
  renderWithProviders(<FlowEdgeRows edges={flowFixture().edges} />);

  const list = screen.getByRole("list", { name: "Stage edges" });
  expect(within(list).getByText("Seed → Render")).toBeVisible();
  expect(within(list).getByText("Tasks created in 24 h: 5")).toBeVisible();
  expect(within(list).getByText("Render → Extract (LLM)")).toBeVisible();
  expect(within(list).getByText("Tasks created in 24 h: 9")).toBeVisible();
  expect(within(list).getByText("Manual only")).toBeVisible();
});

it("FlowEdgeRows shows no list when the flow has no edges", () => {
  renderWithProviders(<FlowEdgeRows edges={[]} />);

  expect(screen.queryByRole("list")).not.toBeInTheDocument();
});
