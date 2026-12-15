from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from finance.models import Requisition
from finance.api.serializers.requisition_serializers import RequisitionSerializer

class RequisitionViewSet(viewsets.ModelViewSet):
    queryset = Requisition.objects.all()
    serializer_class = RequisitionSerializer

    # 1. Requestor submits
    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        req = self.get_object()
        req.status = 'finance_review'
        req.save()
        return Response(RequisitionSerializer(req).data)

    # 2. Finance reviews and forwards to SM
    @action(detail=True, methods=["post"])
    def finance_forward(self, request, pk=None):
        req = self.get_object()
        req.finance_comment = request.data.get("comment", "")
        req.status = 'sent_to_sm'
        req.save()
        return Response(RequisitionSerializer(req).data)

    # 3. SM Approves or Declines
    @action(detail=True, methods=["post"])
    def sm_decision(self, request, pk=None):
        req = self.get_object()
        decision = request.data.get("decision") # 'approve' or 'decline'
        req.sm_comment = request.data.get("comment", "")
        req.status = 'sent_to_director' if decision == 'approve' else 'sm_declined'
        req.save()
        return Response(RequisitionSerializer(req).data)

    # 4. Director Authorizes or Declines
    @action(detail=True, methods=["post"])
    def director_decision(self, request, pk=None):
        req = self.get_object()
        decision = request.data.get("decision") # 'authorize' or 'decline'
        req.director_comment = request.data.get("comment", "")
        req.status = 'authorized' if decision == 'authorize' else 'director_declined'
        req.save()
        return Response(RequisitionSerializer(req).data)

    # 5. Accountant processes payment
    @action(detail=True, methods=["post"])
    def process_payment(self, request, pk=None):
        req = self.get_object()
        req.payment_reference = request.data.get("reference", "")
        req.payment_date = request.data.get("date")
        req.status = 'paid'
        req.save()
        return Response(RequisitionSerializer(req).data)