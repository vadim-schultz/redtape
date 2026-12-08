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

function renderDetail() {
  return renderWithProviders(
    <Routes>
      <Route path="/documents/:id" element={<DocumentDetailPage />} />
    </Routes>,
    { initialEntries: ["/documents/doc-1"] },
  );
}

function documentRequests(fetchMock: ReturnType<typeof vi.fn>): string[] {
  return fetchMock.mock.calls
    .map(([input]) => new URL(String(input)).pathname)
    .filter((path) => path.startsWith("/api/v1/documents/"));
}

it("resolved mode requests the document from /api/v1/documents/:id", async () => {
  const fetchMock = vi.fn(async () => new Response("", { status: 404 }));
  vi.stubGlobal("fetch", fetchMock);

  renderDetail();

  expect(await screen.findByText("Document not found")).toBeVisible();
  expect(documentRequests(fetchMock)).toEqual(["/api/v1/documents/doc-1"]);
});
