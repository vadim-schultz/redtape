import { Card } from "@chakra-ui/react";
import { screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import type { DocumentSummary } from "../../types";
import DocumentCardHeader from "./DocumentCardHeader";

/** Card.Title reads its style from the Card.Root that the list card renders. */
function renderInCard(document: DocumentSummary) {
  return renderWithProviders(
    <Card.Root>
      <DocumentCardHeader document={document} />
    </Card.Root>,
  );
}

function documentSummary(
  overrides: Partial<DocumentSummary> = {},
): DocumentSummary {
  return {
    id: "d-1",
    title: "Passport",
    description: "Proof of identity.",
    tags: [],
    confidence: 0.8,
    rating: 0.8,
    flags: null,
    similarity: null,
    translation: null,
    ...overrides,
  };
}

it("test_document_card_title_carries_the_text_locale", () => {
  renderInCard(documentSummary({ text_locale: "ru" }));

  expect(screen.getByText("Passport")).toHaveAttribute("lang", "ru");
});

it("test_document_card_without_text_locale_sets_no_lang", () => {
  renderInCard(documentSummary());

  expect(screen.getByText("Passport")).not.toHaveAttribute("lang");
});
