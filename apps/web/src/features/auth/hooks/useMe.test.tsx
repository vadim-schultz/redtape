import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { LocaleProvider } from "../../../contexts/LocaleContext";
import { useMe } from "./useMe";

const fetchMock = vi.fn();
const locale = vi.hoisted(() => ({ current: "de" }));

vi.mock("../../../contexts/LocaleContext", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../../contexts/LocaleContext")>()),
  useLocale: () => ({ locale: locale.current }),
}));

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return (
    <QueryClientProvider client={client}>
      <LocaleProvider>{children}</LocaleProvider>
    </QueryClientProvider>
  );
}

function meCalls(): unknown[] {
  return fetchMock.mock.calls.filter(([url]) =>
    String(url).includes("/api/v1/me"),
  );
}

/** The /me body, tagged with the Accept-Language that the request sent. */
function meResponse(init?: RequestInit): Response {
  const lang = new Headers(init?.headers).get("Accept-Language");
  return new Response(
    JSON.stringify({
      id: "user-1",
      email: "ada@example.com",
      display_name: `Ada (${lang})`,
      role: "user",
    }),
  );
}

/** A wrapper around one shared client, so a cached entry survives a rerender. */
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

function renderMe(client: QueryClient) {
  return renderHook(() => useMe("token-1", "user-1"), {
    wrapper: sharedClientWrapper(client),
  });
}

beforeEach(() => {
  locale.current = "de";
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockImplementation(async (_url: string, init?: RequestInit) =>
    meResponse(init),
  );
});
afterEach(() => {
  fetchMock.mockReset();
  vi.unstubAllGlobals();
});

it("useMe · fetches /me only when authenticated", async () => {
  const { result, rerender } = renderHook<
    ReturnType<typeof useMe>,
    { accessToken?: string; userId?: string }
  >(({ accessToken, userId }) => useMe(accessToken, userId), {
    wrapper,
    initialProps: { accessToken: undefined, userId: undefined },
  });

  expect(meCalls()).toHaveLength(0);

  rerender({ accessToken: "token-1", userId: "user-1" });

  await waitFor(() => expect(result.current.isSuccess).toBe(true));
  expect(meCalls()).toHaveLength(1);
});

it("useMe · the cache key holds the locale", async () => {
  const client = newClient();
  const { result } = renderMe(client);

  await waitFor(() => expect(result.current.isSuccess).toBe(true));

  const keys = client
    .getQueryCache()
    .getAll()
    .map((query) => query.queryKey);
  expect(keys).toContainEqual(["me", "user-1", "de"]);
});

it("useMe · switching locale shows no stale language content", async () => {
  const client = newClient();
  const { result, rerender } = renderMe(client);
  await waitFor(() =>
    expect(result.current.data?.display_name).toBe("Ada (de)"),
  );

  locale.current = "en";
  rerender();

  expect(result.current.data?.display_name).not.toBe("Ada (de)");
  await waitFor(() =>
    expect(result.current.data?.display_name).toBe("Ada (en)"),
  );
});

it("useMe · a second visit in the same locale reuses the cache", async () => {
  const client = newClient();
  const first = renderMe(client);
  await waitFor(() => expect(first.result.current.isSuccess).toBe(true));
  const fetchesBefore = meCalls().length;

  const second = renderMe(client);

  expect(second.result.current.data?.display_name).toBe("Ada (de)");
  expect(meCalls()).toHaveLength(fetchesBefore);
});
