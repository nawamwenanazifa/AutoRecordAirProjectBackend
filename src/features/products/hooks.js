import { useState } from "react";
import { Table, Badge, Button, Row, Col, Card, Spinner, Alert } from "react-bootstrap";
import { useEnrollments, useUpdateEnrollment } from "../../products/hooks";

export default function ProductionDashboardPage() {
  // Fetch ONLY confirmed enrollments
  const { data: enrollmentsData, isLoading: enrollmentsLoading, refetch } = useEnrollments({ status: "confirmed" });
  const updateEnrollment = useUpdateEnrollment();
  
  const confirmedOrders = enrollmentsData?.results || enrollmentsData || [];
  const [successMsg, setSuccessMsg] = useState(null);

  const handleMarkReady = (id) => {
    updateEnrollment.mutate(
      { id, payload: { status: "ready_for_scheduling" } },
      { 
        onSuccess: () => {
          setSuccessMsg("Marked as Ready! Notifications sent to Scheduler, Accountant, and Management.");
          refetch();
          setTimeout(() => setSuccessMsg(null), 5000);
        } 
      }
    );
  };

  return (
    <>
      <div className="ara-page__header mb-4">
        <h1 className="ara-page__title">Production Manager</h1>
        <p className="ara-page__subtitle">Process audio and mark ads as ready for scheduling.</p>
      </div>

      {successMsg && <Alert variant="success">{successMsg}</Alert>}

      <Row className="g-4 mb-4 text-center">
        <Col md={12}>
          <Card className="border-0 shadow-sm bg-primary text-white py-3">
            <Card.Body>
              <h5 className="text-white-50">Confirmed Orders (Pending Audio Processing)</h5>
              <h2 className="fw-bold mb-0 display-5">{confirmedOrders.length}</h2>
            </Card.Body>
          </Card>
        </Col>
      </Row>

      <Card className="border-0 shadow-sm">
        <Card.Header className="bg-white py-3">
          <h5 className="mb-0 fw-bold">Ready for Processing</h5>
        </Card.Header>
        <Card.Body className="p-0">
          <Table hover responsive className="mb-0 align-middle">
            <thead className="table-light">
              <tr>
                <th className="ps-4">Client</th>
                <th>Product / Ad</th>
                <th>Enrolled By</th>
                <th>Status</th>
                <th className="text-end pe-4">Action</th>
              </tr>
            </thead>
            <tbody>
              {enrollmentsLoading && <tr><td colSpan={5} className="text-center py-5"><Spinner animation="border" /></td></tr>}
              {!enrollmentsLoading && confirmedOrders.length === 0 && (
                <tr><td colSpan={5} className="text-center py-5 text-muted">No confirmed orders pending audio processing.</td></tr>
              )}
              
              {confirmedOrders.map(order => (
                <tr key={order.id}>
                  {/* 👇 UPDATED TO MATCH SERIALIZER FIELDS 👇 */}
                  <td className="ps-4 fw-bold">{order.client_display || "Unknown Client"}</td>
                  <td>{order.product_name || "Unknown Product"}</td>
                  <td className="small text-muted">{order.enrolled_by_name || "System"}</td>
                  <td><Badge bg="success">CONFIRMED</Badge></td>
                  <td className="text-end pe-4">
                    <Button size="sm" variant="primary" onClick={() => handleMarkReady(order.id)} disabled={updateEnrollment.isPending}>
                      <i className="bi bi-check-circle me-1"/> Mark Ready for Scheduling
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Card.Body>
      </Card>
    </>
  );
}