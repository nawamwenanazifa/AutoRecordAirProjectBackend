import { useState } from "react";
import { Table, Badge, Button, Row, Col, Card, Spinner, Modal, Form, Alert } from "react-bootstrap";
import { useNavigate } from "react-router-dom";
import { useEnrollments, useUpdateEnrollment } from "../../products/hooks"; // Assume you have an update hook

export default function ProductionDashboardPage() {
  const navigate = useNavigate();
  const { data, isLoading } = useEnrollments();
  const updateMutation = useUpdateEnrollment(); // Assuming this exists to change status

  const [showModal, setShowModal] = useState(false);
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [newStatus, setNewStatus] = useState("");

  const enrollments = data?.results || data || [];

  // Categorize based on the handwritten notes
  const pendingOrders = enrollments.filter(e => e.status === "received");
  const processingOrders = enrollments.filter(e => e.status === "processed");
  const scheduledOrders = enrollments.filter(e => e.status === "scheduled");

  const handleUpdateStatus = (order, status) => {
    setSelectedOrder(order);
    setNewStatus(status);
    setShowModal(true);
  };

  const confirmUpdate = () => {
    updateMutation.mutate(
      { id: selectedOrder.id, payload: { status: newStatus } },
      { onSuccess: () => setShowModal(false) }
    );
  };

  const getStatusBadge = (status) => {
    const map = {
      received: "warning text-dark",
      processed: "info text-dark",
      approved: "primary",
      confirmed: "success",
      scheduled: "dark"
    };
    return <Badge bg={map[status] || "secondary"}>{status.toUpperCase()}</Badge>;
  };

  return (
    <>
      <div className="ara-page__header mb-4">
        <h1 className="ara-page__title">Production Manager</h1>
        <p className="ara-page__subtitle">Process client orders and assign broadcast schedules.</p>
      </div>

      <Row className="g-4 mb-4 text-center">
        <Col md={4}>
          <Card className="border-0 shadow-sm bg-warning text-dark py-3">
            <Card.Body>
              <h6>Received & Unprocessed</h6>
              <h3 className="fw-bold mb-0">{pendingOrders.length}</h3>
            </Card.Body>
          </Card>
        </Col>
        <Col md={4}>
          <Card className="border-0 shadow-sm bg-info text-dark py-3">
            <Card.Body>
              <h6>Processed / Pending Scheduling</h6>
              <h3 className="fw-bold mb-0">{processingOrders.length}</h3>
            </Card.Body>
          </Card>
        </Col>
        <Col md={4}>
          <Card className="border-0 shadow-sm bg-dark text-white py-3">
            <Card.Body>
              <h6>Assigned / Scheduled</h6>
              <h3 className="fw-bold mb-0">{scheduledOrders.length}</h3>
            </Card.Body>
          </Card>
        </Col>
      </Row>

      <Card className="border-0 shadow-sm">
        <Card.Header className="bg-white py-3">
          <h5 className="mb-0 fw-bold">Order Pipeline</h5>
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
              {isLoading && <tr><td colSpan={5} className="text-center py-5"><Spinner animation="border" /></td></tr>}
              {!isLoading && enrollments.length === 0 && (
                <tr><td colSpan={5} className="text-center py-5 text-muted">No orders in the pipeline.</td></tr>
              )}
              
              {enrollments.map(order => (
                <tr key={order.id}>
                  <td className="ps-4 fw-bold">{order.client?.display_name}</td>
                  <td>{order.product?.name}</td>
                  <td className="small text-muted">{order.enrolled_by?.first_name || "Cashier"}</td>
                  <td>{getStatusBadge(order.status)}</td>
                  <td className="text-end pe-4">
                    {order.status === 'received' && (
                      <Button size="sm" variant="info" onClick={() => handleUpdateStatus(order, 'processed')}>
                        Mark as Processed
                      </Button>
                    )}
                    {order.status === 'confirmed' && (
                      <Button size="sm" variant="primary" onClick={() => navigate(`/airtime/new?enrollment=${order.id}`)}>
                        Assign Schedule
                      </Button>
                    )}
                    {order.status === 'scheduled' && (
                      <Badge bg="success"><i className="bi bi-check-circle me-1"/> On Air Ready</Badge>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Card.Body>
      </Card>

      {/* Update Status Modal */}
      <Modal show={showModal} onHide={() => setShowModal(false)} centered>
        <Modal.Header closeButton><Modal.Title>Update Order Status</Modal.Title></Modal.Header>
        <Modal.Body>
          <p>Are you sure you want to move <strong>{selectedOrder?.client?.display_name}</strong>'s order to <strong>{newStatus.toUpperCase()}</strong>?</p>
          {newStatus === 'processed' && (
            <Alert variant="warning" className="small">
              This will alert the Manager/Director and Accountant that the ad copy is ready for review and billing.
            </Alert>
          )}
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={() => setShowModal(false)}>Cancel</Button>
          <Button variant="primary" onClick={confirmUpdate}>Confirm Move</Button>
        </Modal.Footer>
      </Modal>
    </>
  );
}