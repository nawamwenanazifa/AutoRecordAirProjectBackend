import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link, useNavigate } from "react-router-dom";
import { Form, Button, Alert, Row, Col } from "react-bootstrap";
import { useQuery } from "@tanstack/react-query";
import { httpGet } from "../../../services/api";
import { useCreateEmployee, useRoles, useDepartments } from "../hooks";
import { useAuthStore } from "../../auth";

const schema = z.object({
  username: z.string().min(3, "Username must be at least 3 characters"),
  email: z.string().email("Enter a valid email"),
  first_name: z.string().min(1, "First name is required"),
  last_name: z.string().min(1, "Last name is required"),
  phone_number: z.string().min(1, "Phone number is required"),
  role_id: z.string().min(1, "Role is required"),
  department_id: z.string().optional(),
  branch_id: z.string().optional(),
  password: z.string().min(8, "Password must be at least 8 characters"),
});

export default function EmployeeCreatePage() {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const createEmployee = useCreateEmployee();
  
  const { data: rolesData } = useRoles();
  const { data: deptsData } = useDepartments();
  
  // Fetch branches (only superusers see all, company admins see their own)
  const { data: branchesData } = useQuery({
    queryKey: ["branches"],
    queryFn: () => httpGet("/branches/"),
  });

  const [serverError, setServerError] = useState(null);

  const roles = rolesData?.results || rolesData || [];
  const departments = deptsData?.results || deptsData || [];
  const branches = branchesData?.results || branchesData || [];

  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm({
    resolver: zodResolver(schema),
    defaultValues: {
      username: "", email: "", first_name: "", last_name: "",
      phone_number: "", role_id: "", department_id: "", branch_id: "", password: "",
    },
  });

  const onSubmit = async (data) => {
    setServerError(null);
    const payload = {
      ...data,
      department_id: data.department_id || null,
      branch_id: data.branch_id || null,
    };
    try {
      await createEmployee.mutateAsync(payload);
      navigate("/employee");
    } catch (err) {
      setServerError(err?.normalized?.message || "Failed to register employee.");
    }
  };

  return (
    <>
      <div className="ara-page__header">
        <div>
          <div className="d-flex align-items-center gap-2 mb-1">
            <Link to="/employee" className="text-muted small text-decoration-none">
              <i className="bi bi-arrow-left me-1" /> Employees
            </Link>
          </div>
          <h1 className="ara-page__title">Register new staff member</h1>
          <p className="ara-page__subtitle">
            {user?.company ? `Adding staff to ${user.company.name}` : "System-level staff creation"}
          </p>
        </div>
      </div>

      <div className="ara-card" style={{ maxWidth: "800px" }}>
        {serverError && <Alert variant="danger">{serverError}</Alert>}
        
        <Form onSubmit={handleSubmit(onSubmit)} noValidate>
          <Row className="mb-3">
            <Col md={6}>
              <Form.Group>
                <Form.Label>First Name</Form.Label>
                <Form.Control {...register("first_name")} isInvalid={!!errors.first_name} />
                <Form.Control.Feedback type="invalid">{errors.first_name?.message}</Form.Control.Feedback>
              </Form.Group>
            </Col>
            <Col md={6}>
              <Form.Group>
                <Form.Label>Last Name</Form.Label>
                <Form.Control {...register("last_name")} isInvalid={!!errors.last_name} />
                <Form.Control.Feedback type="invalid">{errors.last_name?.message}</Form.Control.Feedback>
              </Form.Group>
            </Col>
          </Row>

          <Row className="mb-3">
            <Col md={6}>
              <Form.Group>
                <Form.Label>Username</Form.Label>
                <Form.Control {...register("username")} isInvalid={!!errors.username} />
                <Form.Control.Feedback type="invalid">{errors.username?.message}</Form.Control.Feedback>
              </Form.Group>
            </Col>
            <Col md={6}>
              <Form.Group>
                <Form.Label>Email Address</Form.Label>
                <Form.Control type="email" {...register("email")} isInvalid={!!errors.email} />
                <Form.Control.Feedback type="invalid">{errors.email?.message}</Form.Control.Feedback>
              </Form.Group>
            </Col>
          </Row>

          <Row className="mb-3">
            <Col md={6}>
              <Form.Group>
                <Form.Label>Phone Number</Form.Label>
                <Form.Control {...register("phone_number")} isInvalid={!!errors.phone_number} />
                <Form.Control.Feedback type="invalid">{errors.phone_number?.message}</Form.Control.Feedback>
              </Form.Group>
            </Col>
            <Col md={6}>
              <Form.Group>
                <Form.Label>Password</Form.Label>
                <Form.Control type="password" {...register("password")} isInvalid={!!errors.password} />
                <Form.Control.Feedback type="invalid">{errors.password?.message}</Form.Control.Feedback>
              </Form.Group>
            </Col>
          </Row>

          <Row className="mb-4">
            <Col md={4}>
              <Form.Group>
                <Form.Label>Role</Form.Label>
                <Form.Select {...register("role_id")} isInvalid={!!errors.role_id}>
                  <option value="">— Select a role —</option>
                  {roles.map(r => (
                    <option key={r.id} value={r.id}>{r.name.replace(/_/g, ' ')}</option>
                  ))}
                </Form.Select>
                <Form.Control.Feedback type="invalid">{errors.role_id?.message}</Form.Control.Feedback>
              </Form.Group>
            </Col>
            <Col md={4}>
              <Form.Group>
                <Form.Label>Department (Optional)</Form.Label>
                <Form.Select {...register("department_id")}>
                  <option value="">— No department —</option>
                  {departments.map(d => (
                    <option key={d.id} value={d.id}>{d.name}</option>
                  ))}
                </Form.Select>
              </Form.Group>
            </Col>
            <Col md={4}>
              <Form.Group>
                <Form.Label>Branch (Optional)</Form.Label>
                <Form.Select {...register("branch_id")}>
                  <option value="">— No branch —</option>
                  {branches.map(b => (
                    <option key={b.id} value={b.id}>{b.name}</option>
                  ))}
                </Form.Select>
              </Form.Group>
            </Col>
          </Row>

          <div className="d-flex gap-2">
            <Button type="submit" variant="primary" disabled={isSubmitting}>
              {isSubmitting ? "Registering…" : "Register Employee"}
            </Button>
            <Button type="button" variant="outline-secondary" onClick={() => navigate("/employee")}>Cancel</Button>
          </div>
        </Form>
      </div>
    </>
  );
}