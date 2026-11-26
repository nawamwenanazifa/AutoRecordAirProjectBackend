/*
 * src/features/errors/pages/NotFoundPage.jsx
 * ==========================================
 *
 * The 404 page for unmatched routes.
 *
 * If the user is logged in, offers a link back to the dashboard.
 * If not, offers a link to log in.
 */
import { Link } from "react-router-dom";

import { useAuthStore } from "../../auth";

export default function NotFoundPage() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);

  return (
    <div className="ara-auth-wrapper">
      <div className="ara-auth-card text-center">
        <div className="display-4 text-primary mb-2">404</div>
        <h1 className="h4 mb-2">Page not found</h1>
        <p className="text-muted mb-4">
          The page you were looking for doesn&apos;t exist or has moved.
        </p>
        <Link
          to={isAuthenticated ? "/" : "/login"}
          className="btn btn-primary"
        >
          {isAuthenticated ? "Back to dashboard" : "Sign in"}
        </Link>
      </div>
    </div>
  );
}