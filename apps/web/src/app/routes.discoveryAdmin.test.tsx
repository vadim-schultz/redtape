import { screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import AppLayout from "../components/layout/AppLayout";
import { createFakeAuthGateway } from "../features/auth/services/fakeAuthGateway";
import type { AuthSession } from "../features/auth/services/authGateway";
import { renderWithProviders } from "../test/renderWithProviders";
import App from "./App";

vi.mock("./retryPolicy", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./retryPolicy")>()),
  retryDelay: () => 0,
}));

const session: AuthSession = {
  accessToken: "token-1",
  userId: "user-1",
  email: "admin@example.com",
};

beforeEach(() => window.localStorage.setItem("locale", "en"));
afterEach(() => vi.unstubAllGlobals());

function stubFetch(probeStatus = 200) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input?: unknown) => {
      const pathname = new URL(String(input)).pathname;
      if (pathname.endsWith("/api/v1/me"))
        return new Response(
          JSON.stringify({
            id: "user-1",
            email: session.email,
            display_name: null,
            role: "user",
          }),
        );
      if (pathname.endsWith("/discovery/admin/flow"))
        return probeStatus === 200
          ? new Response(
              JSON.stringify({
                stages: [],
                edges: [],
                allotments: [],
                unused_headroom: [],
              }),
            )
          : new Response("", { status: probeStatus });
      return new Response("", { status: 503 });
    }),
  );
}

function renderAppAt(
  path: string,
  { probeStatus = 200, signedIn = true } = {},
) {
  stubFetch(probeStatus);
  return renderWithProviders(
    <AppLayout>
      <App />
    </AppLayout>,
    {
      initialEntries: [path],
      authGateway: createFakeAuthGateway({
        session: signedIn ? session : null,
      }),
    },
  );
}

it("app · renders the flow page at /admin/discovery/flow", async () => {
  renderAppAt("/admin/discovery/flow");

  expect(
    await screen.findByText("No pipeline stages yet."),
  ).toBeInTheDocument();
});

it("app · renders not-found for a removed discovery path", async () => {
  renderAppAt("/admin/discovery/coverage");

  expect(
    await screen.findByRole("heading", { name: "Page not found" }),
  ).toBeInTheDocument();
});

it("app · renders not-found for an unknown discovery path", async () => {
  renderAppAt("/admin/discovery/unknown");

  expect(
    await screen.findByRole("heading", { name: "Page not found" }),
  ).toBeInTheDocument();
});

it("app · menu Flow link opens the flow page", async () => {
  const { user } = renderAppAt("/documents");

  await user.click(await screen.findByRole("button", { name: "Menu" }));
  await user.click(await screen.findByRole("link", { name: "Flow" }));

  expect(
    await screen.findByText("No pipeline stages yet."),
  ).toBeInTheDocument();
});

it("app · anonymous visitor at /admin/discovery/flow lands on login", async () => {
  renderAppAt("/admin/discovery/flow", { signedIn: false });

  expect(
    await screen.findByRole("button", { name: /send|sign in|log in/i }),
  ).toBeInTheDocument();
});

it.each([
  { status: 403, text: "Access denied", name: "the forbidden view" },
  {
    status: 503,
    text: "Discovery admin is disabled",
    name: "the disabled message with retry",
  },
])("app · probe $status shows $name", async ({ status, text }) => {
  renderAppAt("/admin/discovery/flow", { probeStatus: status });

  expect(await screen.findByText(text)).toBeInTheDocument();
});

it("app · probe 503 offers the retry action", async () => {
  renderAppAt("/admin/discovery/flow", { probeStatus: 503 });

  expect(
    await screen.findByRole("button", { name: "Try again" }),
  ).toBeInTheDocument();
});
