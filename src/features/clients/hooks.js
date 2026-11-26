/*
 * src/features/clients/hooks.js
 * =============================
 *
 * TanStack Query hooks for the clients feature.
 *
 * Every component that touches client data uses these hooks — never
 * the raw api.js functions, never axios directly. That gives us:
 *
 *   - Automatic caching (the same query key returns cached data)
 *   - Automatic refetch on mutation success (via invalidateQueries)
 *   - Automatic loading/error state
 *   - One place to change cache strategy for the whole feature
 *
 * Query key convention
 * --------------------
 * Every query is keyed by a nested array:
 *
 *     ["clients"]                  → list (any params)
 *     ["clients", "list", params]  → list with specific params
 *     ["clients", "detail", id]    → one client
 *     ["clients", "history", id]   → status history
 *
 * The prefix lets us invalidate broadly (`["clients"]` wipes
 * everything) or narrowly (`["clients", "detail", id]` refreshes one).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import * as api from "./api";


/* ============================================================
 * QUERY KEYS
 * ------------------------------------------------------------
 * Centralised so we don't have stringy key construction scattered
 * across components — a typo there silently breaks cache
 * invalidation and nothing errors.
 * ============================================================ */

export const clientKeys = {
  all: ["clients"],
  lists: () => ["clients", "list"],
  list: (params) => ["clients", "list", params],
  details: () => ["clients", "detail"],
  detail: (id) => ["clients", "detail", id],
  history: (id) => ["clients", "history", id],
};


/* ============================================================
 * QUERIES
 * ============================================================ */

export function useClients(params = {}, options = {}) {
  return useQuery({
    queryKey: clientKeys.list(params),
    queryFn: () => api.listClients(params),
    /* keepPreviousData smooths pagination — when the page number
     * changes, the previous page's rows stay visible while the new
     * ones load, so the table doesn't flash empty. */
    placeholderData: (previous) => previous,
    ...options,
  });
}

export function useClient(clientId, options = {}) {
  return useQuery({
    queryKey: clientKeys.detail(clientId),
    queryFn: () => api.getClient(clientId),
    enabled: Boolean(clientId),
    ...options,
  });
}

export function useClientStatusHistory(clientId, options = {}) {
  return useQuery({
    queryKey: clientKeys.history(clientId),
    queryFn: () => api.getClientStatusHistory(clientId),
    enabled: Boolean(clientId),
    ...options,
  });
}


/* ============================================================
 * MUTATIONS
 * ------------------------------------------------------------
 * Every mutation invalidates the broad `["clients"]` prefix on
 * success, which refreshes every list AND every detail view.
 *
 * If we ever need finer control (e.g. an update only refreshes
 * that one client's detail), we can narrow the invalidation. For
 * now, broad is fine — the lists refetch fast and correctness
 * beats micro-optimization.
 * ============================================================ */

export function useCreateClient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload) => api.createClient(payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: clientKeys.all });
    },
  });
}

export function useUpdateClient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ clientId, payload }) => api.updateClient(clientId, payload),
    onSuccess: (_, variables) => {
      qc.invalidateQueries({ queryKey: clientKeys.all });
      qc.invalidateQueries({ queryKey: clientKeys.detail(variables.clientId) });
    },
  });
}

export function useDeleteClient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (clientId) => api.deleteClient(clientId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: clientKeys.all });
    },
  });
}


/* ============================================================
 * STATUS ACTION MUTATIONS
 * ------------------------------------------------------------
 * All three status transitions invalidate the same keys — the
 * client's detail view, the history, and every list (the status
 * filter is common, so a status change can remove a row from the
 * current list).
 * ============================================================ */

export function useSuspendClient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ clientId, reason }) => api.suspendClient(clientId, { reason }),
    onSuccess: (_, variables) => {
      qc.invalidateQueries({ queryKey: clientKeys.all });
      qc.invalidateQueries({ queryKey: clientKeys.detail(variables.clientId) });
      qc.invalidateQueries({ queryKey: clientKeys.history(variables.clientId) });
    },
  });
}

export function useBlacklistClient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ clientId, reason }) => api.blacklistClient(clientId, { reason }),
    onSuccess: (_, variables) => {
      qc.invalidateQueries({ queryKey: clientKeys.all });
      qc.invalidateQueries({ queryKey: clientKeys.detail(variables.clientId) });
      qc.invalidateQueries({ queryKey: clientKeys.history(variables.clientId) });
    },
  });
}

export function useReactivateClient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ clientId, reason }) => api.reactivateClient(clientId, { reason }),
    onSuccess: (_, variables) => {
      qc.invalidateQueries({ queryKey: clientKeys.all });
      qc.invalidateQueries({ queryKey: clientKeys.detail(variables.clientId) });
      qc.invalidateQueries({ queryKey: clientKeys.history(variables.clientId) });
    },
  });
}