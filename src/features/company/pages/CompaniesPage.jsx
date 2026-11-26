import { Link } from "react-router-dom";
import { Table, Badge } from "react-bootstrap";
import { useCompanies } from "../hooks";

export default function CompaniesPage() {
  const { data, isLoading } = useCompanies();
  const companies = data?.results || data || [];

  return (
    <>
      <div className="ara-page__header">
        <div>
          <h1 className="ara-page__title">System Companies (Tenants)</h1>
          <p className="ara-page__subtitle">
            Manage all radio stations subscribed to the platform.
          </p>
        </div>
        {/* This is now a Link to the create page! */}
        <Link to="/companies/new" className="btn btn-primary">
          <i className="bi bi-plus-lg me-1" /> Onboard Company
        </Link>
      </div>

      <div className="ara-card p-0">
        <Table hover responsive className="mb-0 align-middle">
          <thead className="table-light">
            <tr>
              <th>Company Name</th>
              <th>System Code</th>
              <th>Status</th>
              <th className="text-end">Actions</th>
            </tr>
          </thead>
          <tbody>
            {isLoading && <tr><td colSpan={4} className="text-center py-5"><div className="spinner-border text-primary" /></td></tr>}
            {!isLoading && companies.length === 0 && <tr><td colSpan={4} className="text-center py-5 text-muted">No companies found. The database is empty.</td></tr>}
            {companies.map((c) => (
              <tr key={c.id}>
                <td className="fw-semibold">{c.name}</td>
                <td className="font-monospace small">{c.code}</td>
                <td><Badge bg={c.is_active ? "success" : "danger"}>{c.is_active ? "Active" : "Inactive"}</Badge></td>
                <td className="text-end">
                  <button className="btn btn-sm btn-outline-primary" disabled>Manage Branches</button>
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      </div>
    </>
  );
}