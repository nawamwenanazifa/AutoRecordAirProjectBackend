/*
 * src/components/ProtectedRoute.jsx
 * =================================
 *
 * The gate that wraps every authenticated route.
 *
 * Three states it renders:
 *   1. Bootstrapping — the auth store is still checking for a session
 *      (a spinner, so the user doesn't see a flash of "not logged in")
 *   2. Not authenticated — redirect to /login, remembering where they
 *      were trying to go so we can send them back after login
 *   3. Authenticated — render children
 *
 * Usage:
 *     <Route element={<ProtectedRoute />}>
 *       <Route path="/clients" element={<ClientsPage />} />
 *     </Route>
 *
 * The router nests children inside this component via <Outlet />,
 * which is React Router's mechanism for rendering matched child routes.
 */
import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuthStore } from "../features/auth";

export default function ProtectedRoute() {
  const location = useLocation();
  const isLoading = useAuthStore((s) => s.isLoading);
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);

  /* --- Still checking for a session ------------------------------ */
  if (isLoading) {
    return (
      <div className="d-flex align-items-center justify-content-center vh-100">
        <div className="text-center">
          <div className="spinner-border text-primary" role="status" />
          <p className="text-muted mt-3 mb-0">Loading…</p>
        </div>
      </div>
    );
  }

  /* --- No session — send them to login, remembering the target -- */
  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  /* --- Authenticated -------------------------------------------- */
  return <Outlet />;
}