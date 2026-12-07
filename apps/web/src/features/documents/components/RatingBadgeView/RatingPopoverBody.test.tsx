import { screen, within } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import RatingPopoverBody from "./RatingPopoverBody";

beforeEach(() => window.localStorage.setItem("locale", "en"));

const FLAGS = {
  has_category: true,
  has_edges: false,
  has_snapshot: true,
  has_screenshot: true,
};

it("RatingPopoverBody · a table lists the four steps with a check or its absence", () => {
  renderWithProviders(<RatingPopoverBody flags={FLAGS} similarity={0.9} />);

  const rows = within(
    screen.getByRole("table", { name: "Steps" }),
  ).getAllByRole("row");
  // The first row is the DataTable header; the four step rows follow it.
  const steps = rows.slice(1);

  expect(steps).toHaveLength(4);
  expect(within(steps[0]).getByText("Category")).toBeInTheDocument();
  expect(within(steps[0]).getByText("present")).toBeInTheDocument();
  expect(within(steps[1]).getByText("Dependencies")).toBeInTheDocument();
  expect(within(steps[1]).getByText("missing")).toBeInTheDocument();
  expect(screen.getByText("Strong match")).toBeVisible();
});

it("RatingPopoverBody · no similarity row without a similarity", () => {
  renderWithProviders(<RatingPopoverBody flags={FLAGS} similarity={null} />);

  expect(screen.getByRole("table", { name: "Steps" })).toBeVisible();
  expect(screen.queryByText(/match/i)).toBeNull();
});

it("RatingPopoverBody · no table when flags are absent", () => {
  renderWithProviders(<RatingPopoverBody flags={null} similarity={0.9} />);

  expect(screen.getByText("Strong match")).toBeVisible();
  expect(screen.queryByRole("table")).toBeNull();
});
