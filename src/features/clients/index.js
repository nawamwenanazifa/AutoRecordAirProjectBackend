/*
 * src/features/clients/index.js
 * =============================
 *
 * Public API of the clients feature.
 *
 * Callers (routers, other features) import from here. Internal files
 * — hooks, api, components — stay private to the feature.
 */
export {
  useClients,
  useClient,
  useClientStatusHistory,
  useCreateClient,
  useUpdateClient,
  useDeleteClient,
  useSuspendClient,
  useBlacklistClient,
  useReactivateClient,
  clientKeys,
} from "./hooks";