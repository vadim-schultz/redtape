import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, expect, it, vi } from "vitest";

import { fetchDocumentDetail } from "../services/documentsApi";
import type { DocumentDetail } from "../types";
import { useDocumentDetailQuery } from "./useDocumentDetailQuery";

const locale = vi.hoisted(() => ({ current: "de" }));

vi.mock("../../../contexts/LocaleContext", () => ({
  useLocale: () => ({ locale: locale.current }),
}));
vi.mock("../services/documentSource", () => ({
  documentDetailAvailable: true,
}));
vi.mock("../services/documentsApi", () => ({
  fetchDocumentDetail: vi.fn(),
}));

const DE_TITLE = "Aufenthaltsanmeldung";
const EN_TITLE = "Residence registration";

function detailIn(lang: string): DocumentDetail {
  return {
    id: "d1",
    slug: "d1-slug",
    title: lang === "de" ? DE_TITLE : EN_TITLE,
    official_url: null,
    jurisdiction_id: "de-by-m",
    jurisdiction_path: [{ code: "de", name: "Germany", kind: "country" }],
    requirements: [],
    ingress: [],
    egress: [],
    members: [],
    members_truncated: false,
    sources: [],
    screenshots: [],
    representative_candidate_id: null,
  };
}

/** A client with the app's stale time, so a cached entry is reused without a refetch. */
function newClient(): QueryClient {
  return new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: 15_000 } },
  });
}

function renderDetail(client: QueryClient) {
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return renderHook(() => useDocumentDetailQuery("d1"), { wrapper });
}

beforeEach(() => {
  vi.clearAllMocks();
  locale.current = "de";
  vi.mocked(fetchDocumentDetail).mockImplementation(async ({ locale: lang }) =>
    detailIn(lang),
  );
});

it("documents detail key · the cache key holds the locale", async () => {
  const client = newClient();
  const { result } = renderDetail(client);

  await waitFor(() => expect(result.current.isSuccess).toBe(true));

  const keys = client
    .getQueryCache()
    .getAll()
    .map((query) => query.queryKey);
  expect(keys).toContainEqual(["documents", "detail", "d1", "de"]);
});

it("documents detail · a second visit in the same locale reuses the cache", async () => {
  const client = newClient();
  const first = renderDetail(client);
  await waitFor(() => expect(first.result.current.isSuccess).toBe(true));
  const fetchesBefore = vi.mocked(fetchDocumentDetail).mock.calls.length;

  const second = renderDetail(client);

  expect(second.result.current.data?.title).toBe(DE_TITLE);
  expect(vi.mocked(fetchDocumentDetail).mock.calls.length).toBe(fetchesBefore);
});

it("documents detail · switching locale shows no stale language content", async () => {
  const client = newClient();
  const { result, rerender } = renderDetail(client);
  await waitFor(() => expect(result.current.data?.title).toBe(DE_TITLE));

  locale.current = "en";
  rerender();

  expect(result.current.data?.title).not.toBe(DE_TITLE);
  await waitFor(() => expect(result.current.data?.title).toBe(EN_TITLE));
});
