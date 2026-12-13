import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { useSuggestionDetailQuery } from "./useSuggestionDetailQuery";

const fetchMock = vi.fn();
const locale = vi.hoisted(() => ({ current: "de" }));

vi.mock("../../../contexts/LocaleContext", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../../contexts/LocaleContext")>()),
  useLocale: () => ({ locale: locale.current }),
}));

/** The suggestion body, tagged with the Accept-Language that the request sent. */
function suggestionResponse(init?: RequestInit): Response {
  const lang = new Headers(init?.headers).get("Accept-Language");
  return new Response(
    JSON.stringify({ id: "s1", jurisdiction_id: `juris-${lang}` }),
  );
}

function sharedClientWrapper(client: QueryClient) {
  return function SharedClientWrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
  };
}

function newClient(): QueryClient {
  return new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: 15_000 } },
  });
}

function renderSuggestion(client: QueryClient) {
  return renderHook(() => useSuggestionDetailQuery("s1"), {
    wrapper: sharedClientWrapper(client),
  });
}

function detailCalls(): unknown[] {
  return fetchMock.mock.calls.filter(([url]) =>
    String(url).endsWith("/api/v1/suggestions/s1"),
  );
}

beforeEach(() => {
  locale.current = "de";
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockImplementation(async (_url: string, init?: RequestInit) =>
    suggestionResponse(init),
  );
});
afterEach(() => {
  fetchMock.mockReset();
  vi.unstubAllGlobals();
});

it("useSuggestionDetailQuery · the cache key holds the locale", async () => {
  const client = newClient();
  const { result } = renderSuggestion(client);

  await waitFor(() => expect(result.current.isSuccess).toBe(true));

  const keys = client
    .getQueryCache()
    .getAll()
    .map((query) => query.queryKey);
  expect(keys).toContainEqual(["suggestions", "detail", "s1", "de"]);
});

it("useSuggestionDetailQuery · switching locale shows no stale language content", async () => {
  const client = newClient();
  const { result, rerender } = renderSuggestion(client);
  await waitFor(() =>
    expect(result.current.data?.jurisdiction_id).toBe("juris-de"),
  );

  locale.current = "en";
  rerender();

  expect(result.current.data?.jurisdiction_id).not.toBe("juris-de");
  await waitFor(() =>
    expect(result.current.data?.jurisdiction_id).toBe("juris-en"),
  );
});

it("useSuggestionDetailQuery · a second visit in the same locale reuses the cache", async () => {
  const client = newClient();
  const first = renderSuggestion(client);
  await waitFor(() => expect(first.result.current.isSuccess).toBe(true));
  const fetchesBefore = detailCalls().length;

  const second = renderSuggestion(client);

  expect(second.result.current.data?.jurisdiction_id).toBe("juris-de");
  expect(detailCalls()).toHaveLength(fetchesBefore);
});
