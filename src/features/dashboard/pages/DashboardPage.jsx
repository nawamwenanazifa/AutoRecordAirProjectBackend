/*
 * src/features/dashboard/pages/DashboardPage.jsx
 * ==============================================
 *
 * The main landing page. Aggregates data from Clients, Finance,
 * Requisitions, and Reports to give the Director/Manager a full
 * operational overview.
 */
import { Link } from "react-router-dom";
import { Card, Row, Col, Spinner } from "react-bootstrap";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
  Legend,
} from "recharts";

import { useAuthStore } from "../../auth";
import { useClients } from "../../clients";
import { useRequisitionPending, useRequisitionApprovalRate, useMonthlyRevenue, useAirtimeUtilization } from "../../reports";
import { useNotifications } from "../../notifications";

const COLORS = ["#198754", "#ffc107", "#dc3545", "#0dcaf0"];

function StatCard({ title, value, subtitle, icon, color, link }) {
  return (
    <Card className="h-100 border-0 shadow-sm">
      <Card.Body className="d-flex flex-column">
        <div className="d-flex justify-content-between align-items-start mb-3">
          <div className={`bg-${color} bg-opacity-10 p-2 rounded text-${color}`}>
            <i className={`bi ${icon} fs-4`} />
          </div>
          {link && (
            <Link to={link} className="text-muted text-decoration-none small">
              View <i className="bi bi-arrow-right" />
            </Link>
          )}
        </div>
        <h3 className="mb-1 fw-bold">{value}</h3>
        <div className="text-muted small fw-semibold text-uppercase mb-1">{title}</div>
        {subtitle && <div className="text-muted small mt-auto">{subtitle}</div>}
      </Card.Body>
    </Card>
  );
}

export default function DashboardPage() {
  const user = useAuthStore((s) => s.user);

  // Fetch real data
  const { data: clientsData } = useClients({ page_size: 1 });
  const { data: pendingData } = useRequisitionPending();
  const { data: approvalData } = useRequisitionApprovalRate();
  const { data: revenueData } = useMonthlyRevenue();
  const { data: utilizationData } = useAirtimeUtilization();
  const { data: notificationsData } = useNotifications({ page_size: 5 });

  const displayName =
    [user?.first_name, user?.last_name].filter(Boolean).join(" ") ||
    user?.username ||
    "User";

  const isLoading = !clientsData || !pendingData || !approvalData || !revenueData;

  if (isLoading) {
    return (
      <div className="text-center py-5">
        <Spinner animation="border" variant="primary" />
        <p className="text-muted mt-2">Assembling dashboard...</p>
      </div>
    );
  }

  // Format numbers
  const totalClients = clientsData?.count || 0;
  const pendingApprovals =
    (pendingData?.awaiting_finance || 0) +
    (pendingData?.awaiting_station_manager || 0) +
    (pendingData?.awaiting_director || 0);
  
  const latestRevenue = revenueData?.data?.length > 0
    ? revenueData.data[revenueData.data.length - 1].total
    : 0;

  const formatUGX = (val) => `UGX ${Number(val || 0).toLocaleString()}`;

  // Format chart data
  const chartData = revenueData?.data?.map((item) => ({
    month: new Date(item.month).toLocaleDateString(undefined, { month: "short" }),
    revenue: item.total,
  })) || [];

  const pieData = [
    { name: "Approved", value: approvalData?.authorized || 0 },
    { name: "Pending", value: approvalData?.still_open || 0 },
    { name: "Declined", value: approvalData?.declined || 0 },
  ].filter(d => d.value > 0);

  return (
    <>
      {/* ================= HEADER ================= */}
      <div className="ara-page__header">
        <div>
          <h1 className="ara-page__title">Welcome back, {displayName}</h1>
          <p className="ara-page__subtitle">
            {new Date().toLocaleDateString(undefined, { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}
          </p>
        </div>
        <div className="d-flex gap-2">
          <Link to="/clients/new" className="btn btn-outline-primary btn-sm">
            <i className="bi bi-person-plus me-1" /> New Client
          </Link>
          <Link to="/requisitions/new" className="btn btn-primary btn-sm">
            <i className="bi bi-journal-plus me-1" /> New Requisition
          </Link>
        </div>
      </div>

      {/* ================= KPI CARDS ================= */}
      <Row className="g-3 mb-4">
        <Col sm={6} xl={3}>
          <StatCard
            title="Last Month Revenue"
            value={formatUGX(latestRevenue)}
            subtitle="Confirmed payments"
            icon="bi-cash-coin"
            color="success"
            link="/finance/invoices"
          />
        </Col>
        <Col sm={6} xl={3}>
          <StatCard
            title="Pending Approvals"
            value={pendingApprovals}
            subtitle="Requisitions awaiting action"
            icon="bi-hourglass-split"
            color="warning"
            link="/requisitions"
          />
        </Col>
        <Col sm={6} xl={3}>
          <StatCard
            title="Active Clients"
            value={totalClients}
            subtitle="Registered in system"
            icon="bi-people"
            color="primary"
            link="/clients"
          />
        </Col>
        <Col sm={6} xl={3}>
          <StatCard
            title="Airtime Utilization"
            value={`${utilizationData?.utilization_pct || 0}%`}
            subtitle={`${utilizationData?.slot_count || 0} slots scheduled`}
            icon="bi-clock-history"
            color="info"
            link="/airtime"
          />
        </Col>
      </Row>

      {/* ================= CHARTS & ACTIVITY ================= */}
      <Row className="g-3 mb-4">
        {/* Revenue Chart */}
        <Col lg={8}>
          <Card className="h-100 border-0 shadow-sm">
            <Card.Body>
              <h6 className="text-muted text-uppercase mb-4">Revenue Trend (Last 6 Months)</h6>
              {chartData.length === 0 ? (
                <div className="text-center text-muted py-5">No revenue data yet.</div>
              ) : (
                <div style={{ width: "100%", height: 300 }}>
                  <ResponsiveContainer>
                    <LineChart data={chartData} margin={{ top: 5, right: 20, bottom: 5, left: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fontSize: 12, fill: '#64748b' }} />
                      <YAxis axisLine={false} tickLine={false} tick={{ fontSize: 12, fill: '#64748b' }} tickFormatter={(val) => `${val / 1000}k`} />
                      <Tooltip formatter={(value) => formatUGX(value)} />
                      <Line type="monotone" dataKey="revenue" stroke="#0d47a1" strokeWidth={3} dot={{ r: 4 }} activeDot={{ r: 6 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card.Body>
          </Card>
        </Col>

        {/* Requisition Status Pie */}
        <Col lg={4}>
          <Card className="h-100 border-0 shadow-sm">
            <Card.Body>
              <h6 className="text-muted text-uppercase mb-4">Requisition Health</h6>
              {pieData.length === 0 ? (
                <div className="text-center text-muted py-5">No requisitions yet.</div>
              ) : (
                <div style={{ width: "100%", height: 300 }}>
                  <ResponsiveContainer>
                    <PieChart>
                      <Pie data={pieData} cx="50%" cy="50%" innerRadius={60} outerRadius={90} paddingAngle={5} dataKey="value">
                        {pieData.map((entry, index) => (
                          <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip />
                      <Legend verticalAlign="bottom" height={36} iconType="circle" />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card.Body>
          </Card>
        </Col>
      </Row>

      {/* ================= RECENT ACTIVITY ================= */}
      <Row className="g-3">
        <Col md={12}>
          <Card className="border-0 shadow-sm">
            <Card.Body>
              <div className="d-flex justify-content-between align-items-center mb-3">
                <h6 className="text-muted text-uppercase mb-0">Recent Notifications</h6>
                <Link to="/notifications" className="text-decoration-none small">View All</Link>
              </div>
              <div className="list-group list-group-flush">
                {notificationsData?.results?.length === 0 && (
                  <div className="text-muted small py-2">No recent activity.</div>
                )}
                {notificationsData?.results?.map((n) => (
                  <div key={n.id} className="list-group-item px-0 py-3 d-flex gap-3">
                    <div className="text-primary pt-1">
                      <i className="bi bi-info-circle-fill" />
                    </div>
                    <div>
                      <div className="fw-semibold small">{n.title}</div>
                      <div className="text-muted small">{n.body}</div>
                      <div className="text-muted small mt-1" style={{ fontSize: '0.7rem' }}>
                        {new Date(n.created_at).toLocaleString()}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </Card.Body>
          </Card>
        </Col>
      </Row>
    </>
  );
}