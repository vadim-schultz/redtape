import { screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { translationSummaryFixture } from "../../../test/candidateFixtures";
import { CATEGORY_TREE, json } from "../../../test/candidatesApiStub";
import { renderWithProviders } from "../../../test/renderWithProviders";
import { documentCardFixture } from "../documentCardFixture";
import DocumentsListPage from "./DocumentsListPage";

// The source is read once, when its module loads, so the variable is set before any import.
vi.hoisted(() => {
  vi.stubEnv("VITE_DOCUMENTS_SOURCE", "resolved");
});

beforeEach(() => window.localStorage.setItem("locale", "en"));
afterEach(() => vi.unstubAllGlobals());

function stubDocumentsApi(card = documentCardFixture()) {
  const fetchMock = vi.fn(async (input?: unknown) => {
    const url = new URL(String(input));
    if (url.pathname.endsWith("/api/v1/categories")) return json(CATEGORY_TREE);
    if (url.pathname.endsWith("/api/v1/documents"))
      return json({
        items: [card],
        total: 1,
        offset: 0,
        limit: 20,
      });
    return new Response("", { status: 404 });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

it("renders cards from /api/v1/documents and links to /documents/:id when the source is resolved", async () => {
  const fetchMock = stubDocumentsApi();

  renderWithProviders(<DocumentsListPage />, {
    initialEntries: ["/documents"],
  });

  const link = await screen.findByRole("link", { name: /Passport/ });
  expect(link).toHaveAttribute("href", "/documents/d-1");
  const paths = fetchMock.mock.calls.map(
    ([input]) => new URL(String(input)).pathname,
  );
  expect(paths).toContain("/api/v1/documents");
  expect(paths).not.toContain("/api/v1/candidates");
});

it("resolved mode with a keyword query shows no keyword-mode hint", async () => {
  stubDocumentsApi();

  renderWithProviders(<DocumentsListPage />, {
    initialEntries: ["/documents?q=ausweis"],
  });

  await screen.findByRole("link", { name: /Passport/ });
  expect(
    screen.queryByText(
      "Semantic matching is unavailable, so results match words only.",
    ),
  ).toBeNull();
});

it("resolved mode shows no translation trigger for a card that carries one", async () => {
  const fetchMock = stubDocumentsApi(
    documentCardFixture({ translation: translationSummaryFixture() }),
  );

  renderWithProviders(<DocumentsListPage />, {
    initialEntries: ["/documents"],
  });

  await screen.findByRole("link", { name: /Passport/ });
  expect(screen.queryByRole("button", { name: "Show translation" })).toBeNull();
  const paths = fetchMock.mock.calls.map(
    ([input]) => new URL(String(input)).pathname,
  );
  expect(paths.filter((path) => path.endsWith("/translation"))).toEqual([]);
});
