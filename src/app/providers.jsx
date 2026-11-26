/*
 * src/app/providers.jsx
 * =====================
 *
 * Wraps the app in its global providers. Nothing else in the codebase
 * instantiates these.
 *
 * Providers
 * ---------
 *   QueryClientProvider   — TanStack Query. Every useQuery / useMutation
 *                            hook depends on it. Config here sets global
 *                            defaults so individual hooks stay lean.
 *
 *   BrowserRouter         — React Router. Enabled here (not in main.jsx)
 *                            so providers are the single entry point.
 *
 * Order matters: Query wraps Router so that any component (including
 * route components) can call useQuery.
 */
import { useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter } from "react-router-dom";


export default function AppProviders({ children }) {
  /* One QueryClient for the app's lifetime. useMemo/useState keeps it
   * stable across renders — recreating it would wipe the cache. */
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            /* Sensible defaults for an admin app:
             *   - 30s stale time → pages feel instant when navigating back
             *   - no refetch on window focus (it's annoying on dashboards)
             *   - one retry on transient errors, none on 4xx */
            staleTime: 30_000,
            refetchOnWindowFocus: false,
            retry: (failureCount, error) => {
              const status = error?.normalized?.status;
              if (status && status >= 400 && status < 500) return false;
              return failureCount < 1;
            },
          },
          mutations: {
            retry: 0,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>{children}</BrowserRouter>
    </QueryClientProvider>
  );
}