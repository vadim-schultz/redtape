import { screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { translationSummaryFixture } from "../../../../test/candidateFixtures";
import { renderWithProviders } from "../../../../test/renderWithProviders";
import type { DocumentSummary } from "../../types";
import DocumentCard from "./DocumentCard";

const baseDocument: DocumentSummary = {
  id: "doc-1",
  title: "Residency Registration",
  description: null,
  tags: [],
  confidence: 0.5,
  rating: 0.5,
  flags: null,
  similarity: null,
  translation: null,
};

it("card · the served title stays the card link name when a translation exists", async () => {
  renderWithProviders(
    <DocumentCard
      document={{ ...baseDocument, translation: translationSummaryFixture() }}
    />,
  );

  expect(
    await screen.findByRole("link", { name: "Residency Registration" }),
  ).toBeVisible();
});

it("card · candidates mode renders no translation button for a stored translation", async () => {
  renderWithProviders(
    <DocumentCard
      document={{ ...baseDocument, translation: translationSummaryFixture() }}
    />,
  );

  await screen.findByRole("link");

  expect(screen.queryByRole("button", { name: "Show translation" })).toBeNull();
});
