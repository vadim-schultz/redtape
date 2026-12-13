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

const flags = {
  has_category: true,
  has_edges: true,
  has_screenshot: true,
  has_snapshot: true,
};

const neighbour = {
  id: "doc-2",
  slug: "doc-2-slug",
  title: "Meldebescheinigung",
  description: null,
  excerpt: "Vorlage fuer die Anmeldung.",
  procedure_title: "Anmeldung",
  condition: null,
  is_optional: false,
  basis: "explicit",
};

const member = {
  id: "cand-1",
  key: "cand-1-key",
  title: "Anmeldung bei der Meldebehoerde",
  description: null,
  categories: [],
  confidence: 0.8,
  flags,
  method: "singleton",
  rating: 0.7,
};

const source = {
  excerpt: "Die Anmeldung erfolgt innerhalb von zwei Wochen.",
  is_optional: false,
  procedure_title: "Anmeldung",
  role: "required",
  portal_url: null,
  condition: null,
  text_locale: "de",
};

const screenshot = {
  url: "https://example.test/shot.png",
  fetched_at: "2026-12-01T10:00:00Z",
};

/** A document detail as `GET /api/v1/documents/:id` sends it, with every section filled. */
const fullDetail = {
  id: "doc-1",
  slug: "doc-1-slug",
  title: "Residency Registration",
  description: "Register your residence within two weeks.",
  official_url: "https://example.test/official",
  jurisdiction_id: "de-by-m",
  jurisdiction_path: [],
  categories: [],
  flags,
  rating: 0.6,
  confidence: 0.7,
  mention_count: 2,
  description_source: null,
  text_locale: "en",
  representative_candidate_id: "cand-1",
  group: null,
  aliases: [],
  requirements: [],
  ingress: [neighbour],
  egress: [neighbour],
  members: [member, { ...member, id: "cand-2", key: "cand-2-key" }],
  members_truncated: false,
  sources: [source],
  screenshots: [screenshot],
};

/** A detail with no members, no sources and no captures; one prerequisite is kept. */
const bareDetail = {
  ...fullDetail,
  egress: [],
  members: [],
  sources: [],
  screenshots: [],
  representative_candidate_id: null,
};

function renderDetail() {
  return renderWithProviders(
    <Routes>
      <Route path="/documents/:id" element={<DocumentDetailPage />} />
    </Routes>,
    { initialEntries: ["/documents/doc-1"] },
  );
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

/** Assert that each label starts after the one before it in the document. */
function expectInOrder(labels: string[]) {
  const nodes = labels.map((label) => screen.getByText(label));
  for (let i = 1; i < nodes.length; i += 1) {
    const before = nodes[i - 1];
    const after = nodes[i];
    expect(
      before.compareDocumentPosition(after) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  }
}

it("test_document_page_renders_every_section_for_a_full_detail", async () => {
  stubDocumentFetch(fullDetail);
  renderDetail();

  const order = [
    "Residency Registration",
    "Prerequisites",
    "Leads to",
    "Flow",
    "Evidence",
    "Contents",
    "Made up of 2 candidates",
    "Official Source",
  ];
  for (const label of order) {
    expect(await screen.findByText(label)).toBeInTheDocument();
  }
  expectInOrder(order);
});

it("test_document_page_hides_sections_with_no_data", async () => {
  stubDocumentFetch(bareDetail);
  renderDetail();

  // The prerequisite is present, so the page must render its sections before the absence checks run.
  expect(await screen.findByText("Prerequisites")).toBeInTheDocument();
  expect(screen.queryByText(/^Made up of/)).toBeNull();
  expect(screen.queryByText("Sources")).toBeNull();
  expect(screen.queryByText("Evidence")).toBeNull();
});
