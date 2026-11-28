import { apiRequest } from "../../../services/api";
import type { DiscoveryFlowResponse } from "../types";

const FLOW_PATH = "/api/v1/discovery/admin/flow";

/** Locale and bearer token every discovery-admin service call needs. */
export type AdminAuth = { locale: string; accessToken: string };

/** Probe allowlist by reading the flow route, the admin read that remains (server enforces admin emails). */
export async function probeDiscoveryAdminAccess(
  auth: AdminAuth,
): Promise<DiscoveryFlowResponse> {
  return apiRequest<DiscoveryFlowResponse>(FLOW_PATH, auth);
}

/** The pipeline flow: every stage with its state, the edges, the allotments and the unused headroom. */
export async function fetchDiscoveryFlow(
  auth: AdminAuth,
): Promise<DiscoveryFlowResponse> {
  return apiRequest<DiscoveryFlowResponse>(FLOW_PATH, auth);
}
