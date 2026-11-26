/*
 * src/features/clients/api.js
 * ===========================
 *
 * Raw HTTP calls to the /clients/ endpoints. Every function here
 * returns a promise that resolves to the unwrapped response payload.
 *
 * Why a separate api.js from hooks.js
 * -----------------------------------
 * The api.js is what changes when the backend changes. The hooks.js
 * is what changes when the caching strategy changes. Separating them
 * means neither file has to know about the other's concerns.
 *
 * Endpoints used (backend paths, relative to VITE_API_URL):
 *   GET    /clients/                       list (paginated, filterable)
 *   GET    /clients/{id}/                  detail
 *   POST   /clients/                       create
 *   PATCH  /clients/{id}/                  update
 *   DELETE /clients/{id}/                  soft delete
 *   POST   /clients/{id}/suspend/          status: active → suspended
 *   POST   /clients/{id}/blacklist/        status: any → blacklisted
 *   POST   /clients/{id}/reactivate/       status: suspended → active
 *   GET    /clients/{id}/status-history/   status transition log
 */
import { httpGet, httpPost, httpPatch, httpDelete } from "../../services/api";


/* ============================================================
 * LIST
 * ------------------------------------------------------------
 * params (object, optional):
 *   page          1-based page number (backend uses page)
 *   page_size     items per page (default 25)
 *   search        substring match
 *   status        "active" | "suspended" | "blacklisted"
 *   client_type   "company" | "individual"
 *   ordering      e.g. "-created_at"
 *
 * Returns the backend's paginated envelope:
 *   { count, num_pages, current_page, page_size, next, previous, results }
 * ============================================================ */

export async function listClients(params = {}) {
  return httpGet("/clients/", { params });
}


/* ============================================================
 * DETAIL
 * ============================================================ */

export async function getClient(clientId) {
  return httpGet(`/clients/${clientId}/`);
}


/* ============================================================
 * WRITE
 * ============================================================ */

export async function createClient(payload) {
  return httpPost("/clients/", payload);
}

export async function updateClient(clientId, payload) {
  return httpPatch(`/clients/${clientId}/`, payload);
}

export async function deleteClient(clientId) {
  return httpDelete(`/clients/${clientId}/`);
}


/* ============================================================
 * STATUS ACTIONS
 * ------------------------------------------------------------
 * Each action's body carries a `reason` string (optional for
 * suspend/reactivate, required for blacklist — the backend
 * enforces this, and the UI matches).
 * ============================================================ */

export async function suspendClient(clientId, { reason = "" } = {}) {
  return httpPost(`/clients/${clientId}/suspend/`, { reason });
}

export async function blacklistClient(clientId, { reason }) {
  return httpPost(`/clients/${clientId}/blacklist/`, { reason });
}

export async function reactivateClient(clientId, { reason = "" } = {}) {
  return httpPost(`/clients/${clientId}/reactivate/`, { reason });
}


/* ============================================================
 * HISTORY
 * ============================================================ */

export async function getClientStatusHistory(clientId) {
  return httpGet(`/clients/${clientId}/status-history/`);
}