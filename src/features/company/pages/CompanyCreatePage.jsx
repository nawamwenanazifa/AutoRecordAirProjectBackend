import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link, useNavigate } from "react-router-dom";
import { Form, Button, Alert } from "react-bootstrap";
import { useCreateCompany } from "../hooks";

const schema = z.object({
  name: z.string().min(1, "Company name is required"),
  code: z.string().min(2, "Code is required (e.g. GAL)"),
});

export default function CompanyCreatePage() {
  const navigate = useNavigate();
  const createCompany = useCreateCompany();
  const [serverError, setServerError] = useState(null);

  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm({
    resolver: zodResolver(schema),
  });

  const onSubmit = async (data) => {
    setServerError(null);
    try {
      await createCompany.mutateAsync(data);
      navigate("/companies");
    } catch (err) {
      setServerError(err?.normalized?.message || "Failed to create company.");
    }
  };

  return (
    <>
      <div className="ara-page__header">
        <div>
          <div className="d-flex align-items-center gap-2 mb-1">
            <Link to="/companies" className="text-muted small text-decoration-none">
              <i className="bi bi-arrow-left me-1" /> Back to Companies
            </Link>
          </div>
          <h1 className="ara-page__title">Onboard New Company</h1>
          <p className="ara-page__subtitle">Register a new radio station tenant.</p>
        </div>
      </div>

      <div className="ara-card" style={{ maxWidth: "600px" }}>
        {serverError && <Alert variant="danger">{serverError}</Alert>}
        <Form onSubmit={handleSubmit(onSubmit)} noValidate>
          <Form.Group className="mb-3">
            <Form.Label>Company Name</Form.Label>
            <Form.Control {...register("name")} isInvalid={!!errors.name} placeholder="e.g. Galaxy FM Uganda" />
            <Form.Control.Feedback type="invalid">{errors.name?.message}</Form.Control.Feedback>
          </Form.Group>

          <Form.Group className="mb-4">
            <Form.Label>System Code</Form.Label>
            <Form.Control {...register("code")} isInvalid={!!errors.code} placeholder="e.g. GAL" style={{ textTransform: 'uppercase' }} />
            <Form.Control.Feedback type="invalid">{errors.code?.message}</Form.Control.Feedback>
          </Form.Group>

          <div className="d-flex gap-2">
            <Button type="submit" variant="primary" disabled={isSubmitting}>
              {isSubmitting ? "Saving…" : "Create Company"}
            </Button>
            <Button type="button" variant="outline-secondary" onClick={() => navigate("/companies")}>Cancel</Button>
          </div>
        </Form>
      </div>
    </>
  );
}