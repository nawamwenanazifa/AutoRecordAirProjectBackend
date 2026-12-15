/*
 * src/layouts/DashboardLayout.jsx
 * ===============================
 *
 * The authenticated shell: a fixed sidebar on the left, a topbar, and
 * the current page rendered into the main area.
 *
 * The sidebar links are dynamic and depend on the logged-in user's role.
 * - DTL / System Admins see the "System" section (Companies, etc).
 * - Standard branch staff only see operational modules.
 */
import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuthStore } from "../features/auth";
import NotificationBell from "../features/notifications/components/NotificationBell";


export default function DashboardLayout() {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);
  const [isMobileOpen, setIsMobileOpen] = useState(false);

  // Determine if the logged-in user is a DTL / System Admin
  const isSystemAdmin = user?.is_superuser || user?.role?.name === "admin";

  // Build the navigation dynamically
  const NAV_SECTIONS = [
    // ONLY visible to DTL/Developers/Admins
    ...(isSystemAdmin ? [{
      label: "System",
      links: [
        { to: "/companies", label: "Companies", icon: "bi-building" },
      ],
    }] : []),

    {
      label: "Overview",
      links: [
        { to: "/", label: "Dashboard", icon: "bi-speedometer2", end: true },
      ],
    },
    {
      label: "Clients",
      links: [
        { to: "/company", label: "Companies", icon: "bi-building" },
        { to: "/user", label: "Individuals", icon: "bi-person" },
        { to: "/clients", label: "All clients", icon: "bi-people" },
      ],
    },
    {
      label: "Programs",
      links: [
        { to: "/programs", label: "Programs", icon: "bi-broadcast" },
        { to: "/programs/categories", label: "Categories", icon: "bi-tags" },
        { to: "/airtime", label: "Airtime Slots", icon: "bi-clock-history" },
        { to: "/membership", label: "Membership", icon: "bi-link-45deg" },
      ],
    },
    {
      label: "Money",
      links: [
        { to: "/finance/invoices", label: "Invoices", icon: "bi-receipt" },
        { to: "/finance/payments", label: "Payments", icon: "bi-cash-stack" },
        { to: "/finance/expenses", label: "Expenses", icon: "bi-wallet2" },
        { to: "/requisitions", label: "Requisitions", icon: "bi-journal-text" },
      ],
    },
    {
      label: "People",
      links: [
        { to: "/employee", label: "Employees", icon: "bi-person-badge" },
        { to: "/hr", label: "HR", icon: "bi-calendar-check" },
      ],
    },
    {
      label: "Insights",
      links: [
        { to: "/reports", label: "Reports", icon: "bi-bar-chart" },
        { to: "/notifications", label: "Notifications", icon: "bi-bell" },
      ],
    },
  ];

  const displayName =
    [user?.first_name, user?.last_name].filter(Boolean).join(" ") ||
    user?.username ||
    "User";

  const roleName = user?.role?.name || "—";

  const handleLogout = () => {
    logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="ara-shell">
      {/* ================= SIDEBAR ================= */}
      <aside className="ara-sidebar">
        <div className="ara-sidebar__brand">
          <i className="bi bi-broadcast-pin me-2" />
          {import.meta.env.VITE_APP_NAME || "AutoRecords Air"}
        </div>

        <nav className="ara-sidebar__nav">
          {NAV_SECTIONS.map((section) => (
            <div key={section.label}>
              <div className="ara-sidebar__section">{section.label}</div>
              {section.links.map((link) => (
                <NavLink
                  key={link.to}
                  to={link.to}
                  end={link.end}
                  className={({ isActive }) =>
                    `ara-sidebar__link ${isActive ? "is-active" : ""}`
                  }
                >
                  <i className={`bi ${link.icon}`} />
                  <span>{link.label}</span>
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
      </aside>

      {/* ================= MAIN AREA ================= */}
      <div className="ara-main">
        <header className="ara-topbar">
          <div className="d-flex align-items-center gap-2">
            <i className="bi bi-person-circle fs-5 text-muted" />
            <div>
              <div className="fw-semibold" style={{ lineHeight: 1.1 }}>
                {displayName}
              </div>
              <div className="text-muted" style={{ fontSize: "0.78rem" }}>
                {roleName}
              </div>
            </div>
          </div>

          <button
            type="button"
            className="btn btn-sm btn-outline-secondary"
            onClick={handleLogout}
          >
            <i className="bi bi-box-arrow-right me-1" />
            Sign out
          </button>
        </header>

        <main className="ara-page">
          <Outlet />
        </main>
      </div>
    </div>
  );
}