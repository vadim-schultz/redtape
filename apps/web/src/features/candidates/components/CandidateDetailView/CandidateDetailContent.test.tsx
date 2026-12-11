import { screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import {
  candidateDetailFixture,
  documentTranslationFixture,
} from "../../../../test/candidateFixtures";
import {
  documentCalls,
  json,
  stubDocumentTranslationApi,
  translationCalls,
} from "../../../../test/candidatesApiStub";
import { renderWithProviders } from "../../../../test/renderWithProviders";
import CandidateDetailContent from "./CandidateDetailContent";

const DOCUMENT_TITLE_EN = "Document contents";
const DOCUMENT_TITLE_DE = "Dokumentinhalt";
const INGRESS_DE = "Dokumente, die du zuerst brauchst";

beforeEach(() => window.localStorage.setItem("locale", "en"));
afterEach(() => vi.unstubAllGlobals());

function renderContent() {
  return renderWithProviders(
    <CandidateDetailContent
      candidate={candidateDetailFixture()}
      captures={[]}
    />,
  );
}

it("test_contents_load_without_opening_a_panel_for_non_german", async () => {
  const fetchMock = stubDocumentTranslationApi(() =>
    json(documentTranslationFixture()),
  );
  renderContent();

  expect(await screen.findByText("Required documents")).toBeVisible();
  expect(
    screen.getByRole("button", { name: DOCUMENT_TITLE_EN }),
  ).toHaveAttribute("aria-expanded", "true");
  expect(documentCalls(fetchMock)).toHaveLength(1);
});

it("test_german_reader_triggers_no_translation_request", async () => {
  window.localStorage.setItem("locale", "de");
  const fetchMock = stubDocumentTranslationApi(() =>
    json(documentTranslationFixture()),
  );
  renderContent();

  expect(await screen.findByRole("button", { name: INGRESS_DE })).toBeVisible();
  expect(screen.queryByRole("button", { name: DOCUMENT_TITLE_DE })).toBeNull();
  expect(documentCalls(fetchMock)).toHaveLength(0);
  expect(translationCalls(fetchMock)).toHaveLength(0);
});
