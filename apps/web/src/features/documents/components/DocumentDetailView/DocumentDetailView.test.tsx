import { screen } from "@testing-library/react";
import { it, expect } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import type { DocumentDetail } from "../../types";
import DocumentDetailView from "./DocumentDetailView";
import { buildDocumentDetailViewModel } from "./documentDetailViewModel";

/** Labels come back as their keys, so the view model needs no bundle. */
const translate = (key: string) => key;

const status = {
  isLoading: false,
  isRefreshing: false,
  isError: false,
  error: undefined,
  onRetry: () => {},
};

const document: DocumentDetail = {
  id: "doc-1",
  slug: "doc-1-slug",
  title: "Residency Registration",
  official_url: null,
  jurisdiction_id: "de-by-m",
  jurisdiction_path: [],
  requirements: [],
  aliases: [],
  ingress: [],
  egress: [],
  members: [],
  members_truncated: false,
  sources: [],
  screenshots: [],
  representative_candidate_id: null,
};

it("DocumentDetailView · encloses document details in a card", async () => {
  const { container } = renderWithProviders(
    <DocumentDetailView
      status={status}
      onBack={() => {}}
      viewModel={buildDocumentDetailViewModel(document, translate)}
    />,
  );

  const card = container.querySelector(".chakra-card__root");
  expect(card).toBeInTheDocument();
  expect(card).toContainElement(
    await screen.findByText("Residency Registration"),
  );
});

it("DocumentDetailView · keeps the back button outside the card", async () => {
  const { container } = renderWithProviders(
    <DocumentDetailView
      status={status}
      onBack={() => {}}
      viewModel={buildDocumentDetailViewModel(document, translate)}
    />,
  );

  const card = container.querySelector(".chakra-card__root");
  const backButton = await screen.findByRole("button");
  expect(card).not.toContainElement(backButton);
});
