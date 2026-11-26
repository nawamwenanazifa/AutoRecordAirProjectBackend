/*
 * src/features/clients/components/ClientStatusBadge.jsx
 * =====================================================
 *
 * Renders a client's status as a Bootstrap badge with the right
 * color. The mapping lives in one place so every page shows status
 * the same way.
 *
 * Used by the list, detail, and (later) reports pages.
 */
const STATUS_META = {
  active: { className: "text-bg-success", label: "Active" },
  suspended: { className: "text-bg-warning", label: "Suspended" },
  blacklisted: { className: "text-bg-danger", label: "Blacklisted" },
};

export default function ClientStatusBadge({ status }) {
  const meta = STATUS_META[status] || {
    className: "text-bg-secondary",
    label: status || "Unknown",
  };
  return <span className={`badge ${meta.className}`}>{meta.label}</span>;
}