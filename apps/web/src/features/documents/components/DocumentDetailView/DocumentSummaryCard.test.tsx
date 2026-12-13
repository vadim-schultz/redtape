import { screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import type { DocumentDetail } from "../../types";
import DocumentSummaryCard from "./DocumentSummaryCard";

function documentDetail(
  overrides: Partial<DocumentDetail> = {},
): DocumentDetail {
  return {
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
    ...overrides,
  };
}

it("test_document_summary_title_carries_the_text_locale", async () => {
  renderWithProviders(
    <DocumentSummaryCard document={documentDetail({ text_locale: "en" })} />,
  );

  expect(
    await screen.findByRole("heading", { name: "Residency Registration" }),
  ).toHaveAttribute("lang", "en");
});

it("test_document_summary_without_text_locale_sets_no_lang", async () => {
  renderWithProviders(<DocumentSummaryCard document={documentDetail()} />);

  expect(
    await screen.findByRole("heading", { name: "Residency Registration" }),
  ).not.toHaveAttribute("lang");
});
