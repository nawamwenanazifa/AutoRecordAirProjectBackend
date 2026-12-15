/*
 * src/app/router.jsx
 * ==================
 *
 * The route table.
 */
import { Route, Routes } from "react-router-dom";

import ProtectedRoute from "../components/ProtectedRoute";
import AuthLayout from "../layouts/AuthLayout";
import DashboardLayout from "../layouts/DashboardLayout";

import LoginPage from "../features/auth/pages/LoginPage";
import DashboardPage from "../features/dashboard/pages/DashboardPage";
import HRDashboardPage from "../features/dashboard/pages/HRDashboardPage";

import ClientsListPage from "../features/clients/pages/ClientsListPage";
import ClientDetailPage from "../features/clients/pages/ClientDetailPage";
import ClientCreatePage from "../features/clients/pages/ClientCreatePage";
import CompaniesListPage from "../features/clients/pages/CompaniesListPage";
import IndividualsListPage from "../features/clients/pages/IndividualsListPage";

import ProgramsListPage from "../features/programs/pages/ProgramsListPage";
import ProgramDetailPage from "../features/programs/pages/ProgramDetailPage";
import ProgramCreatePage from "../features/programs/pages/ProgramCreatePage";
import ProgramCategoriesPage from "../features/programs/pages/ProgramCategoriesPage";
import AirtimeListPage from "../features/airtime/pages/AirtimeListPage";
import MembershipDashboardPage from "../features/membership/pages/MembershipDashboardPage";

import InvoicesListPage from "../features/finance/pages/InvoicesListPage";
import InvoiceDetailPage from "../features/finance/pages/InvoiceDetailPage";
import InvoiceCreatePage from "../features/finance/pages/InvoiceCreatePage";
import PaymentsListPage from "../features/finance/pages/PaymentsListPage";
import ExpensesListPage from "../features/finance/pages/ExpensesListPage";
import ExpenseCreatePage from "../features/finance/pages/ExpenseCreatePage";

import RequisitionsListPage from "../features/requisitions/pages/RequisitionsListPage";
import RequisitionCreatePage from "../features/requisitions/pages/RequisitionCreatePage";
import RequisitionDetailPage from "../features/requisitions/pages/RequisitionDetailPage";

import EmployeesListPage from "../features/employee/pages/EmployeesListPage";
import EmployeeCreatePage from "../features/employee/pages/EmployeeCreatePage";
import LeavesListPage from "../features/hr/pages/LeavesListPage";
import LeaveCreatePage from "../features/hr/pages/LeaveCreatePage";

import ReportsDashboardPage from "../features/reports/pages/ReportsDashboardPage";
import NotificationsPage from "../features/notifications/pages/NotificationsPage";

// --- System / Multi-Tenant Pages ---
import CompaniesPage from "../features/company/pages/CompaniesPage";
import CompanyCreatePage from "../features/company/pages/CompanyCreatePage";
import BranchesPage from "../features/company/pages/BranchesPage";

import NotFoundPage from "../features/errors/pages/NotFoundPage";


export default function AppRouter() {
  return (
    <Routes>
      {/* ================= PUBLIC ================= */}
      <Route element={<AuthLayout />}>
        <Route path="/login" element={<LoginPage />} />
      </Route>

      {/* ================= AUTHENTICATED ================= */}
      <Route element={<ProtectedRoute />}>
        <Route element={<DashboardLayout />}>
          <Route index element={<DashboardPage />} />
          <Route path="/hr-dashboard" element={<HRDashboardPage />} />

          {/* ---------- System (DTL / Admins) ---------- */}
          <Route path="/companies" element={<CompaniesPage />} />
          <Route path="/companies/new" element={<CompanyCreatePage />} />
          <Route path="/branches" element={<BranchesPage />} />

          {/* ---------- Clients ---------- */}
          <Route path="/clients" element={<ClientsListPage />} />
          <Route path="/clients/new" element={<ClientCreatePage />} />
          <Route path="/clients/:id" element={<ClientDetailPage />} />
          <Route path="/company" element={<CompaniesListPage />} />
          <Route path="/user" element={<IndividualsListPage />} />

          {/* ---------- Programs & Airtime ---------- */}
          <Route path="/programs" element={<ProgramsListPage />} />
          <Route path="/programs/new" element={<ProgramCreatePage />} />
          <Route path="/programs/categories" element={<ProgramCategoriesPage />} />
          <Route path="/programs/:id" element={<ProgramDetailPage />} />
          <Route path="/airtime" element={<AirtimeListPage />} />

          {/* ---------- Membership ---------- */}
          <Route path="/membership" element={<MembershipDashboardPage />} />

          {/* ---------- Finance ---------- */}
          <Route path="/finance" element={<InvoicesListPage />} />
          <Route path="/finance/invoices" element={<InvoicesListPage />} />
          <Route path="/finance/invoices/new" element={<InvoiceCreatePage />} />
          <Route path="/finance/invoices/:id" element={<InvoiceDetailPage />} />
          <Route path="/finance/payments" element={<PaymentsListPage />} />
          <Route path="/finance/expenses" element={<ExpensesListPage />} />
          <Route path="/finance/expenses/new" element={<ExpenseCreatePage />} />

          {/* ---------- Requisitions ---------- */}
          <Route path="/requisitions" element={<RequisitionsListPage />} />
          <Route path="/requisitions/new" element={<RequisitionCreatePage />} />
          <Route path="/requisitions/:id" element={<RequisitionDetailPage />} />

          {/* ---------- People (Employee & HR) ---------- */}
          <Route path="/employee" element={<EmployeesListPage />} />
          <Route path="/employee/new" element={<EmployeeCreatePage />} />
          <Route path="/hr" element={<LeavesListPage />} />
          <Route path="/hr/leave" element={<LeavesListPage />} />
          <Route path="/hr/leave/new" element={<LeaveCreatePage />} />

          {/* ---------- Insights (Reports & Notifications) ---------- */}
          <Route path="/reports" element={<ReportsDashboardPage />} />
          <Route path="/notifications" element={<NotificationsPage />} />
        </Route>
      </Route>

      {/* ================= 404 ================= */}
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}