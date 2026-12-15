import { useState } from "react";
import { Row, Col, Card, Spinner, Badge, Button } from "react-bootstrap";
import { Link } from "react-router-dom";
import { 
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, 
  ResponsiveContainer, PieChart, Pie, Cell, Legend 
} from "recharts";
import { useAuthStore } from "../../auth";
import { useQuery } from "@tanstack/react-query";
import { httpGet } from "../../../services/api";
import ActionGrid from "../components/ActionGrid";

const PIE_COLORS = ["#1f5fbf", "#1e8449", "#b7791f", "#c0392b"];

export default function HRDashboardPage() {
  const [period, setPeriod] = useState(7);
  const user = useAuthStore(s => s.user);
  
  const { data, isLoading, isError } = useQuery({
    queryKey: ["hr-analytics", period],
    queryFn: () => httpGet("/reports/dashboard-analytics/", { params: { period } }),
  });

  if (isLoading) return <div className="text-center py-5"><Spinner animation="border" /></div>;
  if (isError) return <div className="text-danger text-center py-5">Failed to load HR data.</div>;

  const approvals = data?.approvals || {};
  const leaves = approvals.leaves || [];
  const pendingLeavesCount = leaves.length;

  // Mock data for HR-specific stats (You can replace with real API data later)
  const staffCount = 45; // Replace with real query: User.objects.filter(is_active_staff=True).count()
  const attendanceToday = 38; 

  const leaveTrendData = [
    { month: "Jan", approved: 4, rejected: 1 },
    { month: "Feb", approved: 6, rejected: 2 },
    { month: "Mar", approved: 3, rejected: 0 },
    { month: "Apr", approved: 8, rejected: 1 },
    { month: "May", approved: 5, rejected: 2 },
  ];

  const leaveTypeData = [
    { name: "Annual", value: 10 },
    { name: "Sick", value: 4 },
    { name: "Maternity", value: 2 },
    { name: "Paternity", value: 1 },
  ];

  return (
    <div className="container-fluid p-0">
      <div className="d-flex justify-content-between align-items-center mb-4 flex-wrap gap-2">
        <div>
          <h2 className="fw-bold mb-1">HR Overview</h2>
          <p className="text-muted mb-0">Welcome, {user?.first_name}. Here is your HR snapshot.</p>
        </div>
        <div className="d-flex gap-2">
          <Link to="/employee/new" className="btn btn-primary">
            <i className="bi bi-person-plus me-1" /> Register Employee
          </Link>
          <Link to="/hr" className="btn btn-outline-primary">
            <i className="bi bi-calendar-check me-1" /> Manage Leave
          </Link>
        </div>
      </div>

      {/* SUMMARY CARDS */}
      <Row className="g-4 mb-4">
        <Col md={4}>
          <Card className="border-0 shadow-sm bg-primary text-white h-100">
            <Card.Body className="d-flex flex-column align-items-center justify-content-center text-center p-4">
              <i className="bi bi-people fs-1 mb-2 opacity-75" />
              <h3 className="fw-bold mb-1">{staffCount}</h3>
              <p className="mb-0 text-white-50 text-uppercase small fw-bold">Total Staff</p>
            </Card.Body>
          </Card>
        </Col>
        <Col md={4}>
          <Card className="border-0 shadow-sm bg-success text-white h-100">
            <Card.Body className="d-flex flex-column align-items-center justify-content-center text-center p-4">
              <i className="bi bi-person-check fs-1 mb-2 opacity-75" />
              <h3 className="fw-bold mb-1">{attendanceToday}</h3>
              <p className="mb-0 text-white-50 text-uppercase small fw-bold">Clocked In Today</p>
            </Card.Body>
          </Card>
        </Col>
        <Col md={4}>
          <Card className="border-0 shadow-sm bg-warning text-white h-100">
            <Card.Body className="d-flex flex-column align-items-center justify-content-center text-center p-4">
              <i className="bi bi-calendar-x fs-1 mb-2 opacity-75" />
              <h3 className="fw-bold mb-1">{pendingLeavesCount}</h3>
              <p className="mb-0 text-white-50 text-uppercase small fw-bold">Pending Leave Requests</p>
            </Card.Body>
          </Card>
        </Col>
      </Row>

      {/* CHARTS ROW */}
      <Row className="g-4 mb-4">
        {/* Leave Trend Bar Chart */}
        <Col lg={8}>
          <Card className="border-0 shadow-sm h-100">
            <Card.Body>
              <h5 className="fw-bold mb-4">Leave Trend (Approved vs Rejected)</h5>
              <div style={{ width: "100%", height: 300 }}>
                <ResponsiveContainer>
                  <BarChart data={leaveTrendData}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="month" axisLine={false} tickLine={false} />
                    <YAxis allowDecimals={false} axisLine={false} tickLine={false} />
                    <Tooltip cursor={{ fill: "transparent" }} />
                    <Legend verticalAlign="bottom" height={36} />
                    <Bar dataKey="approved" name="Approved" fill="#1e8449" radius={[4, 4, 0, 0]} barSize={30} />
                    <Bar dataKey="rejected" name="Rejected" fill="#c0392b" radius={[4, 4, 0, 0]} barSize={30} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card.Body>
          </Card>
        </Col>

        {/* Leave Types Pie Chart */}
        <Col lg={4}>
          <Card className="border-0 shadow-sm h-100">
            <Card.Body>
              <h5 className="fw-bold mb-4">Leave by Type</h5>
              <div style={{ width: "100%", height: 260 }}>
                <ResponsiveContainer>
                  <PieChart>
                    <Pie data={leaveTypeData} dataKey="value" nameKey="name" innerRadius={60} outerRadius={90} paddingAngle={5}>
                      {leaveTypeData.map((_, i) => <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />)}
                    </Pie>
                    <Tooltip />
                    <Legend verticalAlign="bottom" />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </Card.Body>
          </Card>
        </Col>
      </Row>

      {/* PENDING APPROVALS ROW */}
      <Row className="g-4 mb-4">
        <Col lg={12}>
          <Card className="border-0 shadow-sm h-100">
            <Card.Body>
              <div className="d-flex justify-content-between align-items-center mb-3">
                <h5 className="fw-bold text-warning mb-0">Pending Leave Requests</h5>
                <Link to="/hr" className="btn btn-sm btn-outline-warning">View All</Link>
              </div>
              <div className="d-flex flex-column gap-2">
                {leaves.length === 0 && <p className="text-muted small text-center py-4">No pending leave requests.</p>}
                {leaves.slice(0, 5).map((lv) => (
                  <div key={lv.id} className="border rounded p-3 bg-light d-flex justify-content-between align-items-center">
                    <div>
                      <div className="fw-semibold">{lv.title}</div>
                      <div className="text-muted small">{lv.comment}</div>
                    </div>
                    <Link to="/hr/leave" className="btn btn-sm btn-outline-warning">Review</Link>
                  </div>
                ))}
              </div>
            </Card.Body>
          </Card>
        </Col>
      </Row>

      {/* QUICK ACTIONS */}
      <Card className="border-0 shadow-sm mb-4">
        <Card.Body>
          <h5 className="fw-bold mb-3">Quick Actions</h5>
          <ActionGrid role="hr_officer" variant="tiles" />
        </Card.Body>
      </Card>
    </div>
  );
}