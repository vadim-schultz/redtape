import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { renderWithProviders } from "../../../test/renderWithProviders";
import DocumentDetailPage from "./DocumentDetailPage";

// The source is read once, when its module loads, so the variable is set before any import.
vi.hoisted(() => {
  vi.stubEnv("VITE_DOCUMENTS_SOURCE", "resolved");
});

beforeEach(() => window.localStorage.setItem("locale", "en"));
afterEach(() => vi.unstubAllGlobals());

const TITLE = "Residency Registration";

/** A document detail as `GET /api/v1/documents/:id` sends it; the alias field is left out when `aliases` is undefined. */
function detailWith(aliases: unknown) {
  const detail = {
    id: "doc-1",
    slug: "doc-1-slug",
    title: TITLE,
    description: "Register your residence within two weeks.",
    official_url: null,
    jurisdiction_id: "de-by-m",
    jurisdiction_path: [],
    categories: [],
    flags: {
      has_category: false,
      has_edges: false,
      has_screenshot: false,
      has_snapshot: false,
    },
    rating: 0.6,
    confidence: 0.7,
    mention_count: 1,
    description_source: null,
    text_locale: "en",
    representative_candidate_id: null,
    group: null,
    requirements: [],
    ingress: [],
    egress: [],
    members: [],
    members_truncated: false,
    sources: [],
    screenshots: [],
  };
  return aliases === undefined ? detail : { ...detail, aliases };
}

/** Serve ``detail`` for the document; every other request answers 404. */
function stubDocumentFetch(detail: unknown) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const path = new URL(String(input)).pathname;
    if (path === "/api/v1/documents/doc-1") {
      return new Response(JSON.stringify(detail), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }
    return new Response("", { status: 404 });
  });
  vi.stubGlobal("fetch", fetchMock);
}

function renderDetail() {
  return renderWithProviders(
    <Routes>
      <Route path="/documents/:id" element={<DocumentDetailPage />} />
    </Routes>,
    { initialEntries: ["/documents/doc-1"] },
  );
}

it("test_document_shows_its_other_names_as_chips", async () => {
  stubDocumentFetch(detailWith([{ text: "Anmeldung", text_locale: "de" }]));
  renderDetail();

  expect(await screen.findByText("Also called")).toBeInTheDocument();
  expect(screen.getByText("Anmeldung")).toHaveAttribute("lang", "de");
});

it.each([
  ["the API omits the aliases", undefined],
  ["the only alias equals the title", [{ text: TITLE, text_locale: "en" }]],
])(
  "test_document_without_other_names_shows_no_chips when %s",
  async (_case, aliases) => {
    stubDocumentFetch(detailWith(aliases));
    renderDetail();

    // The title anchors the check: the page must have loaded before the label is looked for.
    expect((await screen.findAllByText(TITLE)).length).toBeGreaterThan(0);
    expect(screen.queryByText("Also called")).toBeNull();
  },
);
