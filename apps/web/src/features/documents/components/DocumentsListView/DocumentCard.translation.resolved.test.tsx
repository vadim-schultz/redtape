import { screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { translationTextFixture } from "../../../../test/candidateFixtures";
import {
  json,
  stubTranslationApi,
  translationCalls,
} from "../../../../test/candidatesApiStub";
import { renderWithProviders } from "../../../../test/renderWithProviders";
import type { DocumentSummary } from "../../types";
import DocumentCard from "./DocumentCard";

// The source is read once, when its module loads, so the variable is set before any import.
vi.hoisted(() => {
  vi.stubEnv("VITE_DOCUMENTS_SOURCE", "resolved");
});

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

// The resolved mapper gives a card no translation (documentMapper), so the component gets null here.
it("card · resolved mode renders no translation trigger and queries no candidate translation route", async () => {
  const fetchMock = stubTranslationApi(() => json(translationTextFixture()));
  renderWithProviders(
    <DocumentCard document={{ ...baseDocument, translation: null }} />,
  );

  await screen.findByRole("link");

  expect(screen.queryByRole("button", { name: "Show translation" })).toBeNull();
  expect(translationCalls(fetchMock)).toEqual([]);
});
