import { screen, waitFor } from "@testing-library/react";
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

const coverageResponse = {
  by_source: { govdata: 3 },
  tasks_pending: 2,
  tasks_failed: 1,
  emit_ready_count: 4,
  task_counts: { total: 3, pending: 2, claimed: 0, completed: 0, failed: 1 },
  task_counts_by_kind: {},
  candidates: { total: 0, staged: 0, emitted: 0, mentions: 0 },
  llm_outcomes: { extracted: 0, no_documents: 0, login_wall: 0, no_content: 0 },
  artifacts: { by_kind: {}, total_bytes: 0, bytes_cap: 8589934592 },
  fetch_attempts_total: 0,
  stale_claims: 0,
  stale_runs: 0,
  failures_by_source: {},
  last_successful_run: null,
};

function Mounted() {
  return (
    <Routes>
      <Route path="/admin/discovery/*" element={<DiscoveryAdminRoutes />} />
    </Routes>
  );
}

beforeEach(() => window.localStorage.setItem("locale", "en"));
afterEach(() => vi.unstubAllGlobals());

function stubDiscoveryFetch(coverageStatus = 200) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input?: unknown) => {
      const pathname = new URL(String(input)).pathname;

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
        return new Response(
          JSON.stringify({ items: [], total: 0, offset: 0, limit: 1 }),
        );
      }

      if (pathname.endsWith("/api/v1/discovery/admin/coverage")) {
        if (coverageStatus !== 200)
          return new Response("", { status: coverageStatus });
        return new Response(JSON.stringify(coverageResponse));
      }

      return new Response("", { status: 503 });
    }),
  );
}

it("DiscoveryAdminRoutes · renders the coverage page at /admin/discovery/coverage", async () => {
  stubDiscoveryFetch();

  renderWithProviders(<Mounted />, {
    initialEntries: ["/admin/discovery/coverage"],
    authGateway: createFakeAuthGateway({ session }),
  });

  expect(
    await screen.findByRole("table", { name: "Task queue" }),
  ).toBeInTheDocument();
});

/** Stub the probe and the flow read with an empty pipeline, the response the flow page renders. */
function stubFlowPage() {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input?: unknown) => {
      const pathname = new URL(String(input)).pathname;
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
        return new Response(
          JSON.stringify({
            stages: [],
            edges: [],
            allotments: [],
            unused_headroom: [],
          }),
        );
      }
      return new Response("", { status: 503 });
    }),
  );
}

it("DiscoveryAdminRoutes · renders the pipeline flow at /admin/discovery/flow", async () => {
  stubFlowPage();

  renderWithProviders(<Mounted />, {
    initialEntries: ["/admin/discovery/flow"],
    authGateway: createFakeAuthGateway({ session }),
  });

  expect(
    await screen.findByText("No pipeline stages yet."),
  ).toBeInTheDocument();
});

it("redirects_index_to_flow: /admin/discovery opens the flow page", async () => {
  stubFlowPage();

  renderWithProviders(<Mounted />, {
    initialEntries: ["/admin/discovery"],
    authGateway: createFakeAuthGateway({ session }),
  });

  expect(
    await screen.findByText("No pipeline stages yet."),
  ).toBeInTheDocument();
});

const REMOVED_ADMIN_PATHS = [
  "catalogue",
  "coverage",
  "tasks",
  "documents",
  "documents/abc",
  "pipeline/abc",
];

it.each(REMOVED_ADMIN_PATHS)(
  "renders_not_found_for_removed_admin_routes: /admin/discovery/%s shows the not-found view",
  async (path) => {
    stubFlowPage();

    renderWithProviders(<Mounted />, {
      initialEntries: [`/admin/discovery/${path}`],
      authGateway: createFakeAuthGateway({ session }),
    });

    expect(
      await screen.findByRole("heading", { name: "Page not found" }),
    ).toBeInTheDocument();
  },
);

it("DiscoveryAdminRoutes · renders a fallback for an unknown discovery path", async () => {
  stubDiscoveryFetch();

  renderWithProviders(<Mounted />, {
    initialEntries: ["/admin/discovery/unknown"],
    authGateway: createFakeAuthGateway({ session }),
  });

  expect(
    await screen.findByRole("heading", { name: "Page not found" }),
  ).toBeInTheDocument();
});

it("DiscoveryCoveragePage · shows an error and retry action when coverage fails", async () => {
  stubDiscoveryFetch(500);

  renderWithProviders(<Mounted />, {
    initialEntries: ["/admin/discovery/coverage"],
    authGateway: createFakeAuthGateway({ session }),
  });

  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Try again" }),
    ).toBeInTheDocument(),
  );
});

function stubGuardedDocumentsFetch(
  adminStatus: number,
  candidateStatus?: number,
) {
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
      if (adminStatus !== 200) return new Response("", { status: adminStatus });
      if (candidateStatus && pathname.includes("/candidates/")) {
        return new Response("", { status: candidateStatus });
      }
      return new Response(
        JSON.stringify({ items: [], total: 0, offset: 0, limit: 20 }),
      );
    }),
  );
  return paths;
}

const candidatesPath = "/api/v1/discovery/admin/candidates";

it("flow route is guarded: a non-admin sees the forbidden view, and the probe is the only flow request", async () => {
  const paths = stubGuardedDocumentsFetch(403);

  renderWithProviders(<Mounted />, {
    initialEntries: ["/admin/discovery/flow"],
    authGateway: createFakeAuthGateway({ session }),
  });

  expect(
    await screen.findByRole("heading", { name: "Access denied" }),
  ).toBeInTheDocument();
  // The admin probe requests the flow route once. The page fetches no flow data after it.
  expect(
    paths.filter((path) => path.endsWith("/api/v1/discovery/admin/flow")),
  ).toHaveLength(1);
});

it("documents route is guarded: a non-admin sees the forbidden view and no candidate request is made", async () => {
  const paths = stubGuardedDocumentsFetch(403);

  renderWithProviders(<Mounted />, {
    initialEntries: ["/admin/discovery/documents"],
    authGateway: createFakeAuthGateway({ session }),
  });

  expect(
    await screen.findByRole("heading", { name: "Access denied" }),
  ).toBeInTheDocument();
  expect(paths.some((path) => path.endsWith(candidatesPath))).toBe(false);
});

it("documents route is guarded: a deployment without discovery shows the disabled view and no candidate request is made", async () => {
  const paths = stubGuardedDocumentsFetch(503);

  renderWithProviders(<Mounted />, {
    initialEntries: ["/admin/discovery/documents"],
    authGateway: createFakeAuthGateway({ session }),
  });

  expect(
    await screen.findByRole("heading", { name: "Discovery admin is disabled" }),
  ).toBeInTheDocument();
  expect(paths.some((path) => path.endsWith(candidatesPath))).toBe(false);
});

it("document route is guarded: a non-admin sees the forbidden view and no candidate request is made", async () => {
  const paths = stubGuardedDocumentsFetch(403);

  renderWithProviders(<Mounted />, {
    initialEntries: ["/admin/discovery/documents/cand-1"],
    authGateway: createFakeAuthGateway({ session }),
  });

  expect(
    await screen.findByRole("heading", { name: "Access denied" }),
  ).toBeInTheDocument();
  expect(paths.some((path) => path.includes("/candidates/"))).toBe(false);
});

it("document route shows not-found for an unknown id", async () => {
  const paths = stubGuardedDocumentsFetch(200, 404);

  renderWithProviders(<Mounted />, {
    initialEntries: ["/admin/discovery/documents/missing-id"],
    authGateway: createFakeAuthGateway({ session }),
  });

  expect(
    await screen.findByRole("heading", { name: "Page not found" }),
  ).toBeInTheDocument();
  expect(
    paths.some((path) => path.endsWith(`${candidatesPath}/missing-id`)),
  ).toBe(true);
});

it("document route loads the candidate for an allowlisted admin", async () => {
  const paths = stubGuardedDocumentsFetch(200, 500);

  renderWithProviders(<Mounted />, {
    initialEntries: ["/admin/discovery/documents/cand-1"],
    authGateway: createFakeAuthGateway({ session }),
  });

  await waitFor(() =>
    expect(
      paths.some((path) => path.endsWith(`${candidatesPath}/cand-1`)),
    ).toBe(true),
  );
  expect(
    screen.queryByRole("heading", { name: "Page not found" }),
  ).not.toBeInTheDocument();
});

it("documents route renders the list for an allowlisted admin", async () => {
  const paths = stubGuardedDocumentsFetch(200);

  renderWithProviders(<Mounted />, {
    initialEntries: ["/admin/discovery/documents"],
    authGateway: createFakeAuthGateway({ session }),
  });

  expect(await screen.findByText("No documents found")).toBeInTheDocument();
  expect(paths.some((path) => path.endsWith(candidatesPath))).toBe(true);
});
