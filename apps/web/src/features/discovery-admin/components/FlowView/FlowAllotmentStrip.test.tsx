import { screen, within } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import FlowAllotmentStrip from "./FlowAllotmentStrip";
import { flowFixture } from "./flowFixture";

beforeEach(() => window.localStorage.setItem("locale", "en"));

it("the strip has one meter per allotment, with its use against the cap", () => {
  renderWithProviders(
    <FlowAllotmentStrip allotments={flowFixture().allotments} />,
  );

  const strip = screen.getByRole("group", { name: "Allotments" });
  expect(within(strip).getByText("Browser seconds")).toBeVisible();
  expect(within(strip).getByText("244 of 570 used, 326 left")).toBeVisible();
});

it("the stacked spend lists what each run stage spent, in words", () => {
  renderWithProviders(
    <FlowAllotmentStrip allotments={flowFixture().allotments} />,
  );

  expect(screen.getByText("Worker drain: 600")).toBeVisible();
  expect(screen.getByText("Embed: 330")).toBeVisible();
});

it("no allotments means no strip at all", () => {
  renderWithProviders(<FlowAllotmentStrip allotments={[]} />);

  expect(
    screen.queryByRole("group", { name: "Allotments" }),
  ).not.toBeInTheDocument();
});

it("each allotment names the period its use is counted in", () => {
  renderWithProviders(
    <FlowAllotmentStrip allotments={flowFixture().allotments} />,
  );

  expect(screen.getAllByText("Period: 2026-11-19")).toHaveLength(2);
  expect(screen.getByText("Period: 2026-11")).toBeVisible();
});

it("a flow with no allotments shows no period line", () => {
  renderWithProviders(<FlowAllotmentStrip allotments={[]} />);

  expect(screen.queryByText(/^Period:/)).not.toBeInTheDocument();
});

it("an exhausted allotment is marked exhausted", () => {
  const [browser] = flowFixture().allotments;
  renderWithProviders(
    <FlowAllotmentStrip allotments={[{ ...browser, exhausted: true }]} />,
  );

  expect(screen.getByText("Exhausted")).toBeVisible();
});

it("an allotment with headroom is not marked exhausted", () => {
  renderWithProviders(
    <FlowAllotmentStrip allotments={flowFixture().allotments} />,
  );

  expect(screen.queryByText("Exhausted")).not.toBeInTheDocument();
});
