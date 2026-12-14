import { fetchJson } from "../utils/apiClient";

/**
 * Fetches live backend status from GET /api/health via the Vite dev proxy.
 */
export function getBackendHealth() {
  return fetchJson("/api/health");
}
