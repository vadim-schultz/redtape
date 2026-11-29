import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { renderWithProviders } from "../../test/renderWithProviders";
import { createFakeAuthGateway } from "../auth/services/fakeAuthGateway";
import type { AuthSession } from "../auth/services/authGateway";
import DiscoveryAdminRoutes from "./routes";

const session: AuthSession = {
  accessToken: "token-1",
  userId: "user-1",
  email: "admin@example.com",
};

const EMPTY_FLOW = {
  stages: [],
  edges: [],
  allotments: [],
  unused_headroom: [],
};

const REMOVED_ADMIN_PATHS = [
  "catalogue",
  "coverage",
  "tasks",
  "documents",
  "documents/abc",
  "pipeline/abc",
];

function Mounted() {
  return (
    <Routes>
      <Route path="/admin/discovery/*" element={<DiscoveryAdminRoutes />} />
    </Routes>
  );
}

beforeEach(() => window.localStorage.setItem("locale", "en"));
afterEach(() => vi.unstubAllGlobals());

/** Serve the user call, and the flow read with `flowStatus`. Returns the paths requested. */
function stubFlow(flowStatus = 200) {
  const paths: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input?: unknown) => {
      const pathname = new URL(String(input)).pathname;
      paths.push(pathname);
      if (pathname.endsWith("/api/v1/me")) {
        return new Response(
          JSON.stringify({
            id: "user-1",
            email: session.email,
            display_name: null,
            role: "user",
          }),
        );
      }
      if (pathname.endsWith("/api/v1/discovery/admin/flow")) {
        return flowStatus === 200
          ? new Response(JSON.stringify(EMPTY_FLOW))
          : new Response("", { status: flowStatus });
      }
      return new Response("", { status: 503 });
    }),
  );
  return paths;
}

function renderAt(path: string) {
  return renderWithProviders(<Mounted />, {
    initialEntries: [path],
    authGateway: createFakeAuthGateway({ session }),
  });
}

it("DiscoveryAdminRoutes · renders the pipeline flow at /admin/discovery/flow", async () => {
  stubFlow();
  renderAt("/admin/discovery/flow");

  expect(
    await screen.findByText("No pipeline stages yet."),
  ).toBeInTheDocument();
});

it("redirects_index_to_flow: /admin/discovery opens the flow page", async () => {
  stubFlow();
  renderAt("/admin/discovery");

  expect(
    await screen.findByText("No pipeline stages yet."),
  ).toBeInTheDocument();
});

it.each(REMOVED_ADMIN_PATHS)(
  "renders_not_found_for_removed_admin_routes: /admin/discovery/%s shows the not-found view",
  async (path) => {
    stubFlow();
    renderAt(`/admin/discovery/${path}`);

    expect(
      await screen.findByRole("heading", { name: "Page not found" }),
    ).toBeInTheDocument();
  },
);

it("DiscoveryAdminRoutes · renders a fallback for an unknown discovery path", async () => {
  stubFlow();
  renderAt("/admin/discovery/unknown");

  expect(
    await screen.findByRole("heading", { name: "Page not found" }),
  ).toBeInTheDocument();
});

it("flow route is guarded: a non-admin sees the forbidden view, and the probe is the only flow request", async () => {
  const paths = stubFlow(403);
  renderAt("/admin/discovery/flow");

  expect(
    await screen.findByRole("heading", { name: "Access denied" }),
  ).toBeInTheDocument();
  // The admin probe requests the flow route once. The page fetches no flow data after it.
  expect(
    paths.filter((path) => path.endsWith("/api/v1/discovery/admin/flow")),
  ).toHaveLength(1);
});

it("flow route is guarded: a deployment without discovery shows the disabled view", async () => {
  stubFlow(503);
  renderAt("/admin/discovery/flow");

  expect(
    await screen.findByRole("heading", { name: "Discovery admin is disabled" }),
  ).toBeInTheDocument();
});
