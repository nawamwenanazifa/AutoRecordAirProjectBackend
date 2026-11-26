import { Table, Badge } from "react-bootstrap";
import { useAuthStore } from "../../auth";
import { useQuery } from "@tanstack/react-query";
import { httpGet } from "../../services/api";

export default function BranchesPage() {
  const user = useAuthStore((s) => s.user);
  
  // Fetch branches from the backend
  const { data, isLoading } = useQuery({
    queryKey: ["branches"],
    queryFn: () => httpGet("/branches/"),
  });

  const branches = data?.results || data || [];

  return (
    <>
      <div className="ara-page__header">
        <div>
          <h1 className="ara-page__title">Manage Branches</h1>
          <p className="ara-page__subtitle">
            Locations under {user?.company?.name || "your company"}.
          </p>
        </div>
        <button className="btn btn-primary" disabled>
          <i className="bi bi-plus-lg me-1" /> Add Branch (Soon)
        </button>
      </div>

      <div className="ara-card p-0">
        <Table hover responsive className="mb-0 align-middle">
          <thead className="table-light">
            <tr>
              <th>Branch Name</th>
              <th>Location</th>
              <th>Status</th>
              <th className="text-end">Actions</th>
            </tr>
          </thead>
          <tbody>
            {isLoading && <tr><td colSpan={4} className="text-center py-5"><div className="spinner-border text-primary" /></td></tr>}
            {!isLoading && branches.length === 0 && (
              <tr>
                <td colSpan={4} className="text-center py-5 text-muted">
                  No branches created yet.
                </td>
              </tr>
            )}
            {branches.map((b) => (
              <tr key={b.id}>
                <td className="fw-semibold">{b.name}</td>
                <td className="text-muted small">{b.location || "—"}</td>
                <td><Badge bg={b.is_active ? "success" : "danger"}>{b.is_active ? "Active" : "Inactive"}</Badge></td>
                <td className="text-end">
                  <button className="btn btn-sm btn-outline-primary" disabled>Edit</button>
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      </div>
    </>
  );
}