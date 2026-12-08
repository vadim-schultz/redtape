import { screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import {
  translationSummaryFixture,
  translationTextFixture,
} from "../../../../test/candidateFixtures";
import {
  json,
  stubTranslationApi,
  translationCalls,
} from "../../../../test/candidatesApiStub";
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

afterEach(() => vi.unstubAllGlobals());

it("card · candidates mode opens the translation through the candidate id", async () => {
  const fetchMock = stubTranslationApi(() => json(translationTextFixture()));
  const { user } = renderWithProviders(
    <DocumentCard
      document={{ ...baseDocument, translation: translationSummaryFixture() }}
    />,
  );

  await user.click(
    await screen.findByRole("button", { name: "Show translation" }),
  );

  await waitFor(() =>
    expect(translationCalls(fetchMock).map((url) => url.pathname)).toEqual([
      "/api/v1/candidates/doc-1/translation",
    ]),
  );
});
