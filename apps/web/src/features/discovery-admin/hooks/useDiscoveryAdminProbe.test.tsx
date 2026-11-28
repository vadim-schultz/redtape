import { screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { createFakeAuthGateway } from "../../auth/services/fakeAuthGateway";
import { renderWithProviders } from "../../../test/renderWithProviders";
import { useDiscoveryAdminProbe } from "./useDiscoveryAdminProbe";

vi.mock("../../../app/retryPolicy", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../../app/retryPolicy")>()),
  retryDelay: () => 0,
}));

const session = { accessToken: "t", userId: "u", email: "a@example.com" };
const FLOW_ROUTE = "/api/v1/discovery/admin/flow";
const ADMIN_ROUTES = "/discovery/admin/";

function ProbeStatus() {
  const probe = useDiscoveryAdminProbe();
  return <p>{`probe:${probe.status}`}</p>;
}

/** Stub the probe: the flow route answers with `status`, every other call succeeds. */
function stubProbe(status: number) {
  const urls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input?: unknown) => {
      urls.push(String(input));
      return String(input).includes(FLOW_ROUTE)
        ? new Response("{}", { status })
        : new Response("{}", { status: 200 });
    }),
  );
  return {
    urls,
    flowRequests: () => urls.filter((url) => url.includes(FLOW_ROUTE)).length,
    otherAdminRequests: () =>
      urls.filter(
        (url) => url.includes(ADMIN_ROUTES) && !url.includes(FLOW_ROUTE),
      ).length,
  };
}

beforeEach(() => window.localStorage.setItem("locale", "en"));
afterEach(() => vi.unstubAllGlobals());

function renderProbe() {
  renderWithProviders(<ProbeStatus />, {
    authGateway: createFakeAuthGateway({ session }),
  });
}

it("probes_the_flow_route_for_admin_access", async () => {
  const probe = stubProbe(200);
  renderProbe();

  await screen.findByText("probe:success", {}, { timeout: 3000 });
  expect(probe.flowRequests()).toBe(1);
  expect(probe.otherAdminRequests()).toBe(0);

  const [flowUrl] = probe.urls.filter((url) => url.includes(FLOW_ROUTE));
  expect(new URL(flowUrl).pathname.endsWith(FLOW_ROUTE)).toBe(true);
  expect(new URL(flowUrl).searchParams.has("limit")).toBe(false);
  expect(new URL(flowUrl).searchParams.has("offset")).toBe(false);
});

it("useDiscoveryAdminProbe · retries 5xx at most twice", async () => {
  const probe = stubProbe(503);
  renderProbe();

  await screen.findByText("probe:error", {}, { timeout: 3000 });
  expect(probe.flowRequests()).toBe(3);
});

it("probe_403_hides_discovery_links", async () => {
  const probe = stubProbe(403);
  renderProbe();

  await screen.findByText("probe:error", {}, { timeout: 3000 });
  expect(probe.flowRequests()).toBe(1);
  expect(probe.otherAdminRequests()).toBe(0);
});

it.each([401, 404])(
  "useDiscoveryAdminProbe · does not retry 4xx (%i)",
  async (status) => {
    const probe = stubProbe(status);
    renderProbe();

    await waitFor(() => expect(probe.flowRequests()).toBe(1));
  },
);
