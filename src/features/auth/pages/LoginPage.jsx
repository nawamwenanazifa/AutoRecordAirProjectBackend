/*
 * src/features/auth/pages/LoginPage.jsx
 * =====================================
 *
 * The login form.
 *
 * Flow:
 *   1. User submits username + password
 *   2. Form validation runs (client-side, zod) — errors shown inline
 *   3. Store's login() action is called — it hits /auth/login/,
 *      stores the tokens, fetches /auth/me/, and updates state
 *   4. On success, redirect to the page they were trying to reach
 *      (or / as fallback)
 *   5. On failure, the store's error message is shown in an alert
 *
 * Validation rules match the backend's minimum: both fields are
 * required. Anything stricter (password complexity) is enforced
 * server-side and shown via the error alert — the frontend doesn't
 * duplicate backend rules that might change.
 */
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { useAuthStore } from "../index";

const schema = z.object({
  username: z.string().min(1, "Username is required"),
  password: z.string().min(1, "Password is required"),
});

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const storeLogin = useAuthStore((s) => s.login);

  const [serverError, setServerError] = useState(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { username: "", password: "" },
  });

  /* If already logged in (e.g. they navigated to /login manually
   * while a session was active), redirect them away. */
  if (isAuthenticated) {
    const from = location.state?.from?.pathname || "/";
    return <Navigate to={from} replace />;
  }

  const onSubmit = async (data) => {
    setServerError(null);
    const result = await storeLogin(data);
    if (result.success) {
      const from = location.state?.from?.pathname || "/";
      navigate(from, { replace: true });
    } else {
      setServerError(result.error?.message || "Login failed.");
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate>
      {serverError && (
        <div className="alert alert-danger" role="alert">
          <i className="bi bi-exclamation-triangle me-2" />
          {serverError}
        </div>
      )}

      <div className="mb-3">
        <label htmlFor="username" className="form-label">
          Username
        </label>
        <input
          id="username"
          type="text"
          autoComplete="username"
          autoFocus
          className={`form-control ${errors.username ? "is-invalid" : ""}`}
          {...register("username")}
        />
        {errors.username && (
          <div className="invalid-feedback">{errors.username.message}</div>
        )}
      </div>

      <div className="mb-3">
        <label htmlFor="password" className="form-label">
          Password
        </label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          className={`form-control ${errors.password ? "is-invalid" : ""}`}
          {...register("password")}
        />
        {errors.password && (
          <div className="invalid-feedback">{errors.password.message}</div>
        )}
      </div>

      <button
        type="submit"
        className="btn btn-primary w-100"
        disabled={isSubmitting}
      >
        {isSubmitting ? (
          <>
            <span
              className="spinner-border spinner-border-sm me-2"
              role="status"
              aria-hidden="true"
            />
            Signing in…
          </>
        ) : (
          "Sign in"
        )}
      </button>
    </form>
  );
}