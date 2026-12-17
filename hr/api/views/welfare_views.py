"""
hr/api/views/welfare_views.py
=============================

HR settings and employee welfare endpoints.

    /hr/employee-types/            list (hr.view_staff); create/edit/delete (hr.manage_settings)
    /hr/settings/                  GET (hr.view_staff); PATCH (hr.manage_settings)
    /hr/paye-bands/                list (hr.view_salary or hr.manage_settings); write (hr.manage_settings)
    /hr/paye-bands/calculate/      POST {gross, nationality}: PAYE and NSSF for one figure
    /hr/payroll/sheet/?period=YYYY-MM&employee_type=<id>   (hr.view_salary)
    /hr/payroll/pay/               POST (hr.pay_salaries)
    /hr/payroll/runs/              payment history (hr.view_salary)
"""
from django.db.models import Count, Q
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from hr.api.permissions import (
    CanManageHRSettings,
    CanPaySalaries,
    CanViewSalary,
    CanViewStaff,
)
from hr.api.serializers.welfare_serializers import (
    EmployeeTypeSerializer,
    HRSettingsSerializer,
    PayeBandSerializer,
    PayeCalculatorSerializer,
    PayrollPaySerializer,
    PayrollRunDetailSerializer,
    PayrollRunListSerializer,
)
from hr.models import EmployeeType, PayeBand, PayrollRun
from hr.services import (
    compute_nssf,
    compute_paye,
    create_employee_type,
    delete_employee_type,
    delete_paye_band,
    get_hr_settings,
    pay_payroll,
    payroll_sheet,
    save_paye_band,
    update_employee_type,
    update_hr_settings,
)

READ_ACTIONS = {"list", "retrieve"}


class EmployeeTypeViewSet(viewsets.ModelViewSet):
    serializer_class = EmployeeTypeSerializer
    pagination_class = None

    def get_queryset(self):
        return EmployeeType.objects.annotate(
            active_employee_count=Count("employees", filter=Q(employees__is_active_staff=True)),
        ).order_by("name")

    def get_permissions(self):
        if self.action in READ_ACTIONS:
            return [CanViewStaff()]
        return [CanManageHRSettings()]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = create_employee_type(actor=request.user, **serializer.validated_data)
        return Response(self.get_serializer(row).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        row = update_employee_type(actor=request.user, type_id=kwargs["pk"], **serializer.validated_data)
        return Response(self.get_serializer(row).data)

    def destroy(self, request, *args, **kwargs):
        delete_employee_type(actor=request.user, type_id=kwargs["pk"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class HRSettingsView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [CanViewStaff()]
        return [CanManageHRSettings()]

    def get(self, request):
        return Response(HRSettingsSerializer(get_hr_settings()).data)

    def patch(self, request):
        serializer = HRSettingsSerializer(get_hr_settings(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        row = update_hr_settings(actor=request.user, **serializer.validated_data)
        return Response(HRSettingsSerializer(row).data)


class PayeBandViewSet(viewsets.ModelViewSet):
    serializer_class = PayeBandSerializer
    pagination_class = None
    queryset = PayeBand.objects.all()

    def get_permissions(self):
        if self.action in READ_ACTIONS or self.action == "calculate":
            return [(CanViewSalary | CanManageHRSettings)()]
        return [CanManageHRSettings()]

    def perform_create(self, serializer):
        serializer.instance = save_paye_band(actor=self.request.user, **serializer.validated_data)

    def perform_update(self, serializer):
        serializer.instance = save_paye_band(
            actor=self.request.user, band_id=serializer.instance.pk, **serializer.validated_data,
        )

    def perform_destroy(self, instance):
        delete_paye_band(actor=self.request.user, band_id=instance.pk)

    @action(detail=False, methods=["post"])
    def calculate(self, request):
        serializer = PayeCalculatorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        gross = serializer.validated_data["gross"]
        paye = compute_paye(gross, serializer.validated_data["nationality"])
        nssf = compute_nssf(gross)
        return Response({"gross": gross, "paye": paye, "nssf": nssf, "net": gross - paye - nssf})


class PayrollViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Payment history, the welfare sheet and the pay action."""

    queryset = PayrollRun.objects.select_related("paid_by", "expense").prefetch_related("lines")

    def get_serializer_class(self):
        if self.action == "retrieve":
            return PayrollRunDetailSerializer
        return PayrollRunListSerializer

    def get_permissions(self):
        if self.action == "pay":
            return [CanPaySalaries()]
        return [CanViewSalary()]

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        if params.get("period"):
            from hr.services.payroll_service import first_of_month

            qs = qs.filter(period=first_of_month(params["period"]))
        if params.get("date_from"):
            qs = qs.filter(paid_on__gte=params["date_from"])
        if params.get("date_to"):
            qs = qs.filter(paid_on__lte=params["date_to"])
        if params.get("employee"):
            qs = qs.filter(lines__employee_id=params["employee"]).distinct()
        return qs

    @action(detail=False, methods=["get"])
    def sheet(self, request):
        return Response(payroll_sheet(
            period=request.query_params.get("period"),
            employee_type_id=request.query_params.get("employee_type") or None,
        ))

    @action(detail=False, methods=["post"])
    def pay(self, request):
        serializer = PayrollPaySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        run = pay_payroll(
            actor=request.user,
            employee_ids=data["employees"],
            pay_type=data["pay_type"],
            money_source=data["money_source"],
            period=data.get("period"),
            paid_on=data.get("paid_on"),
            notes=data.get("notes", ""),
        )
        return Response(PayrollRunDetailSerializer(run).data, status=status.HTTP_201_CREATED)


__all__ = ["EmployeeTypeViewSet", "HRSettingsView", "PayeBandViewSet", "PayrollViewSet"]
