/*
 * src/features/clients/pages/ClientsListPage.jsx
 * ==============================================
 *
 * The client list page. First real feature page.
 *
 * State kept locally (URL params come later):
 *   - search:    free-text filter
 *   - status:    dropdown filter
 *   - page:      pagination
 *
 * Data comes from useClients(), which caches and manages the request.
 *
 * What is NOT here yet (next message):
 *   - Row-click navigation to detail
 *   - "New client" button + create form
 *   - Suspend / blacklist / reactivate actions
 */
import { useState } from "react";

import ClientStatusBadge from "../components/ClientStatusBadge";
import { useClients } from "../hooks";

export default function ClientsListPage() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);

  const params = { page, search: search || undefined, status: status || undefined };
  const { data, isLoading, isError, error, isFetching } = useClients(params);

  const rows = data?.results || [];
  const totalPages = data?.num_pages || 1;

  return (
    <>
      {/* ================= HEADER ================= */}
      <div className="ara-page__header">
        <div>
          <h1 className="ara-page__title">Clients</h1>
          <p className="ara-page__subtitle">
            All registered clients — companies and individuals.
          </p>
        </div>
        <button type="button" className="btn btn-primary" disabled>
          <i className="bi bi-plus-lg me-1" />
          New client
          <span className="badge text-bg-secondary ms-2">soon</span>
        </button>
      </div>

      {/* ================= FILTERS ================= */}
      <div className="ara-card mb-3">
        <div className="row g-2">
          <div className="col-12 col-md-6">
            <div className="input-group">
              <span className="input-group-text">
                <i className="bi bi-search" />
              </span>
              <input
                type="text"
                className="form-control"
                placeholder="Search by name, code, email, or phone…"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
              />
            </div>
          </div>
          <div className="col-12 col-md-3">
            <select
              className="form-select"
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="suspended">Suspended</option>
              <option value="blacklisted">Blacklisted</option>
            </select>
          </div>
          <div className="col-12 col-md-3 text-md-end">
            <div className="text-muted small pt-md-2">
              {isFetching && (
                <>
                  <span
                    className="spinner-border spinner-border-sm me-2"
                    role="status"
                  />
                  Updating…
                </>
              )}
              {!isFetching && data && (
                <>
                  {data.count} {data.count === 1 ? "client" : "clients"}
                </>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* ================= TABLE ================= */}
      <div className="ara-card p-0">
        <div className="ara-table-wrapper">
          <table className="table table-hover align-middle">
            <thead className="table-light">
              <tr>
                <th style={{ width: "140px" }}>Code</th>
                <th>Name</th>
                <th style={{ width: "130px" }}>Type</th>
                <th style={{ width: "130px" }}>Status</th>
                <th>Email</th>
                <th>Phone</th>
                <th style={{ width: "140px" }}>Created</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td colSpan={7} className="text-center py-5">
                    <div className="spinner-border text-primary" role="status" />
                    <div className="text-muted mt-2">Loading clients…</div>
                  </td>
                </tr>
              )}

              {isError && (
                <tr>
                  <td colSpan={7} className="text-center py-5">
                    <div className="text-danger">
                      <i className="bi bi-exclamation-triangle me-2" />
                      {error?.normalized?.message || "Failed to load clients."}
                    </div>
                  </td>
                </tr>
              )}

              {!isLoading && !isError && rows.length === 0 && (
                <tr>
                  <td colSpan={7} className="text-center py-5 text-muted">
                    <i className="bi bi-inbox fs-3 d-block mb-2" />
                    No clients found.
                  </td>
                </tr>
              )}

              {!isLoading &&
                !isError &&
                rows.map((client) => (
                  <tr key={client.id}>
                    <td className="text-muted small">{client.client_code}</td>
                    <td className="fw-semibold">{client.display_name}</td>
                    <td className="text-capitalize text-muted small">
                      {client.client_type}
                    </td>
                    <td>
                      <ClientStatusBadge status={client.status} />
                    </td>
                    <td className="text-muted small">{client.email || "—"}</td>
                    <td className="text-muted small">{client.phone_number}</td>
                    <td className="text-muted small">
                      {new Date(client.created_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>

        {/* ================= PAGINATION ================= */}
        {totalPages > 1 && (
          <div className="d-flex justify-content-between align-items-center p-3 border-top">
            <div className="text-muted small">
              Page {data.current_page} of {totalPages}
            </div>
            <div className="btn-group btn-group-sm">
              <button
                type="button"
                className="btn btn-outline-secondary"
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={!data?.previous}
              >
                <i className="bi bi-chevron-left" /> Previous
              </button>
              <button
                type="button"
                className="btn btn-outline-secondary"
                onClick={() => setPage((p) => p + 1)}
                disabled={!data?.next}
              >
                Next <i className="bi bi-chevron-right" />
              </button>
            </div>
          </div>
        )}
      </div>
    </>
  );
}