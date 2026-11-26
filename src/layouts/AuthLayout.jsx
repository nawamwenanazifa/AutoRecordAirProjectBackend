/*
 * src/layouts/AuthLayout.jsx
 * ==========================
 *
 * The layout for unauthenticated pages — login, and later password
 * reset, 2FA, etc.
 *
 * Renders the page in a centered card on the tinted background
 * defined in index.css (`.ara-auth-wrapper`).
 *
 * The page component is rendered via <Outlet />, so this layout can
 * wrap every auth route:
 *
 *     <Route element={<AuthLayout />}>
 *       <Route path="/login" element={<LoginPage />} />
 *     </Route>
 */
import { Outlet } from "react-router-dom";

export default function AuthLayout() {
  return (
    <div className="ara-auth-wrapper">
      <div className="ara-auth-card">
        <div className="ara-auth-card__brand">
          <h1>{import.meta.env.VITE_APP_NAME || "AutoRecords Air"}</h1>
          <p>HR &amp; Finance Management</p>
        </div>
        <Outlet />
      </div>
    </div>
  );
}