import { act, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import RelatedDocumentsSection from "./RelatedDocumentsSection";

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

/** One sibling as `GET /api/v1/documents/:id/related` sends it: a document card. */
function sibling(id: string, title: string) {
  return {
    id,
    slug: `${id}-slug`,
    title,
    description: `About ${title}`,
    categories: [],
    mention_count: 1,
    confidence: 0.7,
    flags,
    rating: 0.6,
    translation: null,
    group: { code: "residency", label: "Residency", text_locale: "en" },
  };
}

/** Serve ``body`` for the related route of ``doc-1``; every other request answers 404. */
function stubRelated(body: unknown) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = new URL(String(input));
    if (url.pathname === "/api/v1/documents/doc-1/related") {
      return new Response(JSON.stringify(body), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }
    return new Response("", { status: 404 });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** The requests that went to the related route, so the locale bundle request does not count. */
function relatedCalls(fetchMock: ReturnType<typeof stubRelated>) {
  return fetchMock.mock.calls.filter(
    ([input]) => new URL(String(input)).pathname.endsWith("/related"),
  );
}

/** Wait until the section has asked for its related documents and the answer has been read. */
async function settle(fetchMock: ReturnType<typeof stubRelated>) {
  await waitFor(() => expect(relatedCalls(fetchMock)).toHaveLength(1));
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

it("test_related_section_shows_cards_for_group_siblings", async () => {
  const fetchMock = stubRelated({
    items: [
      sibling("doc-2", "Meldebescheinigung"),
      sibling("doc-3", "Anmeldebestaetigung"),
    ],
    group_total: 3,
  });
  renderWithProviders(<RelatedDocumentsSection documentId="doc-1" />);

  expect(await screen.findByText("Related documents")).toBeInTheDocument();
  expect(
    screen.getByRole("link", { name: "Meldebescheinigung" }),
  ).toHaveAttribute("href", "/documents/doc-2");
  expect(
    screen.getByRole("link", { name: "Anmeldebestaetigung" }),
  ).toHaveAttribute("href", "/documents/doc-3");

  const [requested] = relatedCalls(fetchMock);
  expect(new URL(String(requested[0])).searchParams.get("limit")).toBe("6");
});

it("test_no_group_means_no_related_section", async () => {
  const fetchMock = stubRelated({ items: [], group_total: 0 });
  renderWithProviders(<RelatedDocumentsSection documentId="doc-1" />);

  await settle(fetchMock);
  expect(screen.queryByText("Related documents")).toBeNull();
  expect(screen.queryByRole("link")).toBeNull();
});
