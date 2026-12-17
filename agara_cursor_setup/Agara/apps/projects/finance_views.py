from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.projects.models import Expense
from apps.core.permissions import (
    CanDeleteFinance,
    CanManageFinance,
    CanPermanentlyDeleteRecords,
    IsAdminOrClientReadOnly,
    IsAdminUser,
    IsStudioOrClientScoped,
    IsStudioPermission,
)
from apps.projects.selectors import (
    get_active_expense,
    get_active_invoice,
    get_active_payment,
    get_active_project,
    get_finance_summary_for_project,
    get_global_finance_summary,
    list_deleted_expenses,
    list_deleted_invoices,
    list_deleted_payments,
    list_expenses,
    list_invoices,
    list_payments,
)
from apps.projects.serializers import (
    ClientGlobalFinanceSummarySerializer,
    ClientInvoiceSerializer,
    ClientPaymentSerializer,
    ClientProjectFinanceSummarySerializer,
    ExpenseSerializer,
    ExpenseWriteSerializer,
    GlobalFinanceSummarySerializer,
    InvoiceSerializer,
    InvoiceWriteSerializer,
    PaymentSerializer,
    PaymentWriteSerializer,
    ProjectFinanceSummarySerializer,
)
from apps.projects.services import (
    CrossProjectInvoiceError,
    ExpenseAlreadyActiveError,
    ExpenseNotDeletedError,
    FinanceRecordNotFoundError,
    InvalidInvoiceError,
    InvalidProjectError,
    InvoiceAlreadyActiveError,
    InvoiceDeletionBlockedError,
    InvoiceNotDeletedError,
    InvoicePermanentDeleteBlockedError,
    PaymentAlreadyActiveError,
    PaymentNotDeletedError,
    PaymentRestoreBlockedError,
    ProjectNotFoundError,
    create_expense,
    create_invoice,
    create_payment,
    permanent_delete_expense,
    permanent_delete_invoice,
    permanent_delete_payment,
    restore_expense,
    restore_invoice,
    restore_payment,
    soft_delete_expense,
    soft_delete_invoice,
    soft_delete_payment,
    update_expense,
    update_invoice,
    update_payment,
)



class FinancePagination(PageNumberPagination):
    page_size = 20

    def get_paginated_response(self, data):
        return Response({
            "success": True,
            "count": self.page.paginator.count,
            "next": self.get_next_link(),
            "previous": self.get_previous_link(),
            "data": data,
        })


def _error_response(errors, status_code):
    return Response({"success": False, "errors": errors}, status=status_code)


def _parse_project_id_query_param(request):
    """Parse optional project_id/projectId query param matching deleted-list views."""
    project_id = request.query_params.get("project_id") or request.query_params.get("projectId")
    if project_id is not None and not str(project_id).isdigit():
        return None, _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)
    return (int(project_id) if project_id else None), None


class ProjectInvoiceListCreateView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticated(), IsStudioOrClientScoped("finance.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        return [IsAuthenticated(), IsStudioPermission("finance.create")]

    def get(self, request, project_id):
        if get_active_project(project_id, user=request.user) is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        status_param = request.query_params.get("status")
        queryset = list_invoices(user=request.user, project_id=project_id, status=status_param)
        paginator = FinancePagination()
        page = paginator.paginate_queryset(queryset, request)
        if request.user.role == UserRole.CLIENT:
            serializer = ClientInvoiceSerializer(page, many=True)
        else:
            serializer = InvoiceSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request, project_id):
        serializer = InvoiceWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            invoice = create_invoice(
                user=request.user,
                project_id=project_id,
                validated_data=serializer.validated_data,
                request=request,
            )
        except ProjectNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)

        return Response(
            {"success": True, "data": InvoiceSerializer(invoice).data},
            status=status.HTTP_201_CREATED,
        )


class InvoiceListView(APIView):
    def get_permissions(self):
        return [IsAuthenticated(), IsStudioOrClientScoped("finance.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]

    def get(self, request):
        project_id, error_response = _parse_project_id_query_param(request)
        if error_response is not None:
            return error_response

        status_param = request.query_params.get("status")
        queryset = list_invoices(
            user=request.user,
            project_id=project_id,
            status=status_param,
        )
        paginator = FinancePagination()
        page = paginator.paginate_queryset(queryset, request)
        if request.user.role == UserRole.CLIENT:
            serializer = ClientInvoiceSerializer(page, many=True)
        else:
            serializer = InvoiceSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class InvoiceDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticated(), IsStudioOrClientScoped("finance.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        if self.request.method in ("PATCH", "PUT"):
            return [IsAuthenticated(), IsStudioPermission("finance.update")]
        if self.request.method == "DELETE":
            return [IsAuthenticated(), IsStudioPermission("finance.delete")]
        return [IsAuthenticated(), IsStudioPermission("finance.view")]

    def get(self, request, invoice_id):
        invoice = get_active_invoice(invoice_id, user=request.user, required_permission="finance.view")
        if invoice is None:
            return _error_response({"non_field_errors": ["Invoice not found."]}, status.HTTP_404_NOT_FOUND)

        if request.user.role == UserRole.CLIENT:
            return Response({"success": True, "data": ClientInvoiceSerializer(invoice).data})
        return Response({"success": True, "data": InvoiceSerializer(invoice).data})

    def patch(self, request, invoice_id):
        invoice = get_active_invoice(invoice_id, user=request.user, required_permission="finance.update")
        if invoice is None:
            return _error_response({"non_field_errors": ["Invoice not found."]}, status.HTTP_404_NOT_FOUND)

        serializer = InvoiceWriteSerializer(invoice, data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            invoice = update_invoice(
                user=request.user,
                invoice=invoice,
                validated_data=serializer.validated_data,
                request=request,
            )
        except (ProjectNotFoundError, FinanceRecordNotFoundError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except CrossProjectInvoiceError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        return Response({"success": True, "data": InvoiceSerializer(invoice).data})

    def delete(self, request, invoice_id):
        invoice = get_active_invoice(invoice_id, user=request.user, required_permission="finance.delete")
        if invoice is None:
            return _error_response({"non_field_errors": ["Invoice not found."]}, status.HTTP_404_NOT_FOUND)

        try:
            soft_delete_invoice(user=request.user, invoice=invoice, request=request)
        except (ProjectNotFoundError, FinanceRecordNotFoundError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvoiceDeletionBlockedError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True}, status=status.HTTP_200_OK)


class InvoiceDeletedListView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission(("finance.restore", "finance.delete"))]

    def get(self, request):
        project_id = request.query_params.get("project_id") or request.query_params.get("projectId")
        if project_id is not None and not str(project_id).isdigit():
            return _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)

        queryset = list_deleted_invoices(
            project_id=int(project_id) if project_id else None,
            user=request.user,
        )
        paginator = FinancePagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = InvoiceSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class InvoiceRestoreView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("finance.restore")]

    def post(self, request, invoice_id):
        try:
            invoice = restore_invoice(user=request.user, invoice_id=invoice_id, request=request)
        except FinanceRecordNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (InvoiceAlreadyActiveError, InvalidProjectError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True, "data": InvoiceSerializer(invoice).data}, status=status.HTTP_200_OK)


class InvoicePermanentDeleteView(APIView):
    permission_classes = [IsAuthenticated, CanPermanentlyDeleteRecords]

    def delete(self, request, invoice_id):
        try:
            permanent_delete_invoice(user=request.user, invoice_id=invoice_id, request=request)
        except FinanceRecordNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (InvoiceNotDeletedError, InvoicePermanentDeleteBlockedError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True}, status=status.HTTP_200_OK)


class ProjectExpenseListCreateView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticated(), IsStudioPermission("finance.view")]
        return [IsAuthenticated(), IsStudioPermission("finance.create")]

    def get(self, request, project_id):
        if get_active_project(project_id, user=request.user) is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        queryset = list_expenses(project_id=project_id, user=request.user)
        paginator = FinancePagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = ExpenseSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request, project_id):
        serializer = ExpenseWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            expense = create_expense(
                user=request.user,
                project_id=project_id,
                validated_data=serializer.validated_data,
                request=request,
            )
        except ProjectNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)

        return Response(
            {"success": True, "data": ExpenseSerializer(expense).data},
            status=status.HTTP_201_CREATED,
        )


class ExpenseListView(APIView):
    def get_permissions(self):
        return [IsAuthenticated(), IsStudioPermission("finance.view")]

    def get(self, request):
        if request.user.role == UserRole.CLIENT:
            paginator = FinancePagination()
            page = paginator.paginate_queryset(Expense.objects.none(), request)
            return paginator.get_paginated_response([])

        project_id, error_response = _parse_project_id_query_param(request)
        if error_response is not None:
            return error_response

        queryset = list_expenses(
            project_id=project_id,
            user=request.user,
        )
        paginator = FinancePagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = ExpenseSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class ExpenseDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("PATCH", "PUT"):
            return [IsAuthenticated(), IsStudioPermission("finance.update")]
        if self.request.method == "DELETE":
            return [IsAuthenticated(), IsStudioPermission("finance.delete")]
        return [IsAuthenticated(), IsStudioPermission("finance.view")]

    def get(self, request, expense_id):
        expense = get_active_expense(expense_id, user=request.user, required_permission="finance.view")
        if expense is None:
            return _error_response({"non_field_errors": ["Expense not found."]}, status.HTTP_404_NOT_FOUND)

        return Response({"success": True, "data": ExpenseSerializer(expense).data})

    def patch(self, request, expense_id):
        expense = get_active_expense(expense_id, user=request.user, required_permission="finance.update")
        if expense is None:
            return _error_response({"non_field_errors": ["Expense not found."]}, status.HTTP_404_NOT_FOUND)

        serializer = ExpenseWriteSerializer(expense, data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            expense = update_expense(
                user=request.user,
                expense=expense,
                validated_data=serializer.validated_data,
                request=request,
            )
        except (ProjectNotFoundError, FinanceRecordNotFoundError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True, "data": ExpenseSerializer(expense).data})

    def delete(self, request, expense_id):
        expense = get_active_expense(expense_id, user=request.user, required_permission="finance.delete")
        if expense is None:
            return _error_response({"non_field_errors": ["Expense not found."]}, status.HTTP_404_NOT_FOUND)

        try:
            soft_delete_expense(user=request.user, expense=expense, request=request)
        except (ProjectNotFoundError, FinanceRecordNotFoundError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True}, status=status.HTTP_200_OK)


class ExpenseDeletedListView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission(("finance.restore", "finance.delete"))]

    def get(self, request):
        project_id = request.query_params.get("project_id") or request.query_params.get("projectId")
        if project_id is not None and not str(project_id).isdigit():
            return _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)

        queryset = list_deleted_expenses(
            project_id=int(project_id) if project_id else None,
            user=request.user,
        )
        paginator = FinancePagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = ExpenseSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class ExpenseRestoreView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("finance.restore")]

    def post(self, request, expense_id):
        try:
            expense = restore_expense(user=request.user, expense_id=expense_id, request=request)
        except FinanceRecordNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (ExpenseAlreadyActiveError, InvalidProjectError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True, "data": ExpenseSerializer(expense).data}, status=status.HTTP_200_OK)


class ExpensePermanentDeleteView(APIView):
    permission_classes = [IsAuthenticated, CanPermanentlyDeleteRecords]

    def delete(self, request, expense_id):
        try:
            permanent_delete_expense(user=request.user, expense_id=expense_id, request=request)
        except FinanceRecordNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except ExpenseNotDeletedError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True}, status=status.HTTP_200_OK)


class ProjectPaymentListCreateView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticated(), IsStudioOrClientScoped("finance.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        return [IsAuthenticated(), IsStudioPermission("finance.create")]

    def get(self, request, project_id):
        if get_active_project(project_id, user=request.user) is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        queryset = list_payments(user=request.user, project_id=project_id)
        paginator = FinancePagination()
        page = paginator.paginate_queryset(queryset, request)
        if request.user.role == UserRole.CLIENT:
            serializer = ClientPaymentSerializer(page, many=True)
        else:
            serializer = PaymentSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request, project_id):
        serializer = PaymentWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            payment = create_payment(
                user=request.user,
                project_id=project_id,
                validated_data=serializer.validated_data,
                request=request,
            )
        except ProjectNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidInvoiceError as exc:
            return _error_response({"invoice_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except CrossProjectInvoiceError as exc:
            return _error_response({"invoice_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response(
            {"success": True, "data": PaymentSerializer(payment).data},
            status=status.HTTP_201_CREATED,
        )


class PaymentListView(APIView):
    def get_permissions(self):
        return [IsAuthenticated(), IsStudioOrClientScoped("finance.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]

    def get(self, request):
        project_id, error_response = _parse_project_id_query_param(request)
        if error_response is not None:
            return error_response

        queryset = list_payments(
            user=request.user,
            project_id=project_id,
        )
        paginator = FinancePagination()
        page = paginator.paginate_queryset(queryset, request)
        if request.user.role == UserRole.CLIENT:
            serializer = ClientPaymentSerializer(page, many=True)
        else:
            serializer = PaymentSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class PaymentDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticated(), IsStudioOrClientScoped("finance.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        if self.request.method in ("PATCH", "PUT"):
            return [IsAuthenticated(), IsStudioPermission("finance.update")]
        if self.request.method == "DELETE":
            return [IsAuthenticated(), IsStudioPermission("finance.delete")]
        return [IsAuthenticated(), IsStudioPermission("finance.view")]

    def get(self, request, payment_id):
        payment = get_active_payment(payment_id, user=request.user, required_permission="finance.view")
        if payment is None:
            return _error_response({"non_field_errors": ["Payment not found."]}, status.HTTP_404_NOT_FOUND)

        if request.user.role == UserRole.CLIENT:
            return Response({"success": True, "data": ClientPaymentSerializer(payment).data})
        return Response({"success": True, "data": PaymentSerializer(payment).data})

    def patch(self, request, payment_id):
        payment = get_active_payment(payment_id, user=request.user, required_permission="finance.update")
        if payment is None:
            return _error_response({"non_field_errors": ["Payment not found."]}, status.HTTP_404_NOT_FOUND)

        serializer = PaymentWriteSerializer(payment, data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            payment = update_payment(
                user=request.user,
                payment=payment,
                validated_data=serializer.validated_data,
                request=request,
            )
        except (ProjectNotFoundError, FinanceRecordNotFoundError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidInvoiceError as exc:
            return _error_response({"invoice_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except CrossProjectInvoiceError as exc:
            return _error_response({"invoice_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True, "data": PaymentSerializer(payment).data})

    def delete(self, request, payment_id):
        payment = get_active_payment(payment_id, user=request.user, required_permission="finance.delete")
        if payment is None:
            return _error_response({"non_field_errors": ["Payment not found."]}, status.HTTP_404_NOT_FOUND)

        try:
            soft_delete_payment(user=request.user, payment=payment, request=request)
        except (ProjectNotFoundError, FinanceRecordNotFoundError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True}, status=status.HTTP_200_OK)


class PaymentDeletedListView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission(("finance.restore", "finance.delete"))]

    def get(self, request):
        project_id = request.query_params.get("project_id") or request.query_params.get("projectId")
        if project_id is not None and not str(project_id).isdigit():
            return _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)

        queryset = list_deleted_payments(
            project_id=int(project_id) if project_id else None,
            user=request.user,
        )
        paginator = FinancePagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = PaymentSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class PaymentRestoreView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("finance.restore")]

    def post(self, request, payment_id):
        try:
            payment = restore_payment(user=request.user, payment_id=payment_id, request=request)
        except FinanceRecordNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (PaymentAlreadyActiveError, InvalidProjectError, PaymentRestoreBlockedError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True, "data": PaymentSerializer(payment).data}, status=status.HTTP_200_OK)


class PaymentPermanentDeleteView(APIView):
    permission_classes = [IsAuthenticated, CanPermanentlyDeleteRecords]

    def delete(self, request, payment_id):
        try:
            permanent_delete_payment(user=request.user, payment_id=payment_id, request=request)
        except FinanceRecordNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except PaymentNotDeletedError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True}, status=status.HTTP_200_OK)


class ProjectFinanceSummaryView(APIView):
    def get_permissions(self):
        return [IsAuthenticated(), IsStudioOrClientScoped("finance.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]

    def get(self, request, project_id):
        if get_active_project(project_id, user=request.user) is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        summary = get_finance_summary_for_project(project_id, user=request.user)
        if summary is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        if request.user.role == UserRole.CLIENT:
            serializer = ClientProjectFinanceSummarySerializer(summary)
        else:
            serializer = ProjectFinanceSummarySerializer(summary)
        return Response({"success": True, "data": serializer.data})


class GlobalFinanceSummaryView(APIView):
    def get_permissions(self):
        return [IsAuthenticated(), IsStudioOrClientScoped("finance.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]

    def get(self, request):
        summary = get_global_finance_summary(user=request.user)
        if request.user.role == UserRole.CLIENT:
            serializer = ClientGlobalFinanceSummarySerializer(summary)
        else:
            serializer = GlobalFinanceSummarySerializer(summary)
        return Response({"success": True, "data": serializer.data})
