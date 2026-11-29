import { screen, within } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import type { FlowTranslation as Translation } from "../../types";
import FlowTranslation from "./FlowTranslation";

beforeEach(() => window.localStorage.setItem("locale", "en"));

const translation: Translation = {
  denominator: 40,
  snapshot_denominator: 25,
  locales: [
    {
      locale: "de",
      translated: 30,
      stale: 2,
      pending: 5,
      claimed: 1,
      failed: 2,
      snapshot: { translated: 20, skipped: 1, stale: 0, pending: 3, failed: 1 },
    },
    {
      locale: "pl",
      translated: 10,
      stale: 0,
      pending: 20,
      claimed: 0,
      failed: 0,
      snapshot: { translated: 5, skipped: 0, stale: 1, pending: 0, failed: 0 },
    },
  ],
};

it("FlowTranslation lists each locale with its translated card and snapshot counts", () => {
  renderWithProviders(<FlowTranslation translation={translation} />);

  const cards = screen.getByRole("table", {
    name: "Card translation by locale",
  });
  expect(within(cards).getByRole("row", { name: /^de/ })).toHaveTextContent(
    "30",
  );
  expect(within(cards).getByRole("row", { name: /^pl/ })).toHaveTextContent(
    "10",
  );

  const snapshots = screen.getByRole("table", {
    name: "Page snapshots by locale",
  });
  expect(within(snapshots).getByRole("row", { name: /^de/ })).toHaveTextContent(
    "20",
  );
});

it("FlowTranslation shows the empty note and no rows when no denominator is set", () => {
  renderWithProviders(
    <FlowTranslation
      translation={{ denominator: 0, snapshot_denominator: 0, locales: [] }}
    />,
  );

  expect(
    screen.getByText("No candidate has a German card or a snapshot yet."),
  ).toBeVisible();
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
});
