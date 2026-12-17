from decimal import Decimal

from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import (
    CanPermanentlyDeleteRecords,
    IsAdminUser,
    IsStudioPermission,
    RequireActionPermission,
)
from apps.quotations.selectors import (
    get_active_quotation,
    get_deleted_quotation,
    get_line_item,
    get_quotation_version,
    list_deleted_quotations,
    list_line_items,
    list_quotation_versions,
    list_quotations,
)
from apps.quotations.serializers import (
    BoqLineItemCreateSerializer,
    LineItemUpdateSerializer,
    ManualLineItemCreateSerializer,
    QuotationCreateSerializer,
    QuotationCreateWithBoqSerializer,
    QuotationSerializer,
    QuotationStatusUpdateSerializer,
    QuotationUpdateSerializer,
    QuotationVersionCreateSerializer,
    QuotationVersionDiscountSerializer,
    QuotationVersionSerializer,
    QuotationVersionUpdateSerializer,
    QuotationLineItemSerializer,
)
from apps.quotations.services import (
    FrozenVersionError,
    InvalidBoqItemError,
    InvalidProjectError,
    InvalidStatusTransitionError,
    QuotationAlreadyActiveError,
    QuotationNotDeletedError,
    QuotationNotFoundError,
    QuotationPdfUploadError,
    QuotationPermanentDeleteBlockedError,
    QuotationStatusLockedError,
    QuotationVersionNotFoundError,
    SupersededVersionError,
    add_boq_line_item,
    add_manual_line_item,
    create_quotation,
    create_quotation_version,
    create_quotation_with_boq_items,
    delete_line_item,
    freeze_quotation_version,
    generate_quotation_version_pdf,
    permanent_delete_quotation,
    restore_quotation,
    soft_delete_quotation,
    update_line_item,
    update_quotation,
    update_quotation_status,
    update_quotation_version,
    update_quotation_version_discount,
)


class QuotationPagination(PageNumberPagination):
    page_size = 20

    def get_paginated_response(self, data):
        return Response(
            {
                "success": True,
                "count": self.page.paginator.count,
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
                "data": data,
            }
        )


def _error_response(errors, status_code):
    return Response({"success": False, "errors": errors}, status=status_code)


class QuotationListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "quotations.view",
        "POST": "quotations.create",
    }

    def get(self, request):
        project_id = request.query_params.get("project_id") or request.query_params.get("projectId")
        client_id = request.query_params.get("client_id") or request.query_params.get("clientId")
        status_filter = request.query_params.get("status")

        if project_id is not None and not str(project_id).isdigit():
            return _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)
        if client_id is not None and not str(client_id).isdigit():
            return _error_response({"client_id": ["Invalid client ID."]}, status.HTTP_400_BAD_REQUEST)

        queryset = list_quotations(
            project_id=int(project_id) if project_id else None,
            client_id=int(client_id) if client_id else None,
            status=status_filter,
            user=request.user,
        )
        paginator = QuotationPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(QuotationSerializer(page, many=True).data)

    def post(self, request):
        if request.data.get("boq_item_ids"):
            serializer = QuotationCreateWithBoqSerializer(data=request.data)
        else:
            serializer = QuotationCreateSerializer(data=request.data)

        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            if request.data.get("boq_item_ids"):
                quotation, version = create_quotation_with_boq_items(
                    user=request.user,
                    project=serializer.validated_data["project"],
                    title=serializer.validated_data["title"],
                    tax_rate=serializer.validated_data["tax_rate"],
                    boq_item_ids=serializer.validated_data["boq_item_ids"],
                    discount=serializer.validated_data["discount"],
                    revision_notes=serializer.validated_data.get("revision_notes", ""),
                    valid_until=serializer.validated_data.get("valid_until"),
                    request=request,
                )
            else:
                quotation = create_quotation(
                    user=request.user,
                    project=serializer.validated_data["project"],
                    title=serializer.validated_data["title"],
                    valid_until=serializer.validated_data.get("valid_until"),
                    tax_rate=serializer.validated_data.get("tax_rate", Decimal("0.00")),
                    discount=serializer.validated_data.get("discount", Decimal("0.00")),
                    items=serializer.validated_data.get("items"),
                    request=request,
                )
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidBoqItemError as exc:
            return _error_response({"boq_item_ids": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        quotation_data = QuotationSerializer(quotation).data
        return Response(
            {
                "success": True,
                "data": quotation_data,
            },
            status=status.HTTP_201_CREATED,
        )


class QuotationDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "quotations.view",
        "PATCH": "quotations.update",
        "PUT": "quotations.update",
        "DELETE": "quotations.delete",
    }

    def get(self, request, quotation_id):
        quotation = get_active_quotation(quotation_id, user=request.user)
        if quotation is None:
            return _error_response({"non_field_errors": ["Quotation not found."]}, status.HTTP_404_NOT_FOUND)
        quotation_data = QuotationSerializer(quotation).data
        return Response({
            "success": True,
            "data": quotation_data,
        })

    def patch(self, request, quotation_id):
        quotation = get_active_quotation(quotation_id, user=request.user)
        if quotation is None:
            return _error_response({"non_field_errors": ["Quotation not found."]}, status.HTTP_404_NOT_FOUND)

        serializer = QuotationUpdateSerializer(data=request.data, partial=True, context={"quotation": quotation})
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            quotation = update_quotation(
                user=request.user,
                quotation=quotation,
                validated_data=serializer.validated_data,
                request=request,
            )
        except InvalidStatusTransitionError as exc:
            return _error_response({"status": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except QuotationNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidBoqItemError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except (FrozenVersionError, SupersededVersionError, QuotationStatusLockedError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        quotation_data = QuotationSerializer(quotation).data
        return Response({
            "success": True,
            "data": quotation_data,
        })

    def delete(self, request, quotation_id):
        quotation = get_active_quotation(quotation_id, user=request.user)
        if quotation is None:
            return _error_response({"non_field_errors": ["Quotation not found."]}, status.HTTP_404_NOT_FOUND)

        try:
            soft_delete_quotation(user=request.user, quotation=quotation, request=request)
        except QuotationNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        return Response({"success": True}, status=status.HTTP_200_OK)


class QuotationDeletedListView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission(("quotations.restore", "quotations.delete"))]

    def get(self, request):
        project_id = request.query_params.get("project_id") or request.query_params.get("projectId")
        client_id = request.query_params.get("client_id") or request.query_params.get("clientId")

        if project_id is not None and not str(project_id).isdigit():
            return _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)
        if client_id is not None and not str(client_id).isdigit():
            return _error_response({"client_id": ["Invalid client ID."]}, status.HTTP_400_BAD_REQUEST)

        queryset = list_deleted_quotations(
            project_id=int(project_id) if project_id else None,
            client_id=int(client_id) if client_id else None,
            user=request.user,
        )
        paginator = QuotationPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(QuotationSerializer(page, many=True).data)


class QuotationRestoreView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("quotations.restore")]

    def post(self, request, quotation_id):
        try:
            quotation = restore_quotation(user=request.user, quotation_id=quotation_id, request=request)
        except QuotationNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (QuotationAlreadyActiveError, InvalidProjectError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True, "data": QuotationSerializer(quotation).data}, status=status.HTTP_200_OK)


class QuotationPermanentDeleteView(APIView):
    permission_classes = [IsAuthenticated, CanPermanentlyDeleteRecords]

    def delete(self, request, quotation_id):
        try:
            permanent_delete_quotation(user=request.user, quotation_id=quotation_id, request=request)
        except QuotationNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (QuotationNotDeletedError, QuotationPermanentDeleteBlockedError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True}, status=status.HTTP_200_OK)


class QuotationVersionListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "quotations.view",
        "POST": "quotations.create",
    }

    def get(self, request, quotation_id):
        quotation = get_active_quotation(quotation_id, user=request.user)
        if quotation is None:
            return _error_response({"non_field_errors": ["Quotation not found."]}, status.HTTP_404_NOT_FOUND)

        versions = list_quotation_versions(quotation_id=quotation_id, user=request.user)
        return Response(
            {
                "success": True,
                "versions": QuotationVersionSerializer(versions, many=True).data,
            }
        )

    def post(self, request, quotation_id):
        quotation = get_active_quotation(quotation_id, user=request.user)
        if quotation is None:
            return _error_response({"non_field_errors": ["Quotation not found."]}, status.HTTP_404_NOT_FOUND)

        serializer = QuotationVersionCreateSerializer(data=request.data, context={"quotation": quotation})
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            version = create_quotation_version(
                user=request.user,
                quotation=quotation,
                revision_notes=serializer.validated_data.get("revision_notes", ""),
                discount=serializer.validated_data.get("discount", 0),
                copy_from_current=serializer.validated_data.get("copy_from_current", False),
                request=request,
            )
        except QuotationNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        return Response(
            {"success": True, "version": QuotationVersionSerializer(version).data},
            status=status.HTTP_201_CREATED,
        )


class QuotationVersionDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "quotations.view",
        "PATCH": "quotations.update",
        "PUT": "quotations.update",
    }

    def get(self, request, version_id):
        version = get_quotation_version(version_id, user=request.user)
        if version is None:
            return _error_response({"non_field_errors": ["Quotation version not found."]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True, "version": QuotationVersionSerializer(version).data})

    def patch(self, request, version_id):
        version = get_quotation_version(version_id, user=request.user)
        if version is None:
            return _error_response({"non_field_errors": ["Quotation version not found."]}, status.HTTP_404_NOT_FOUND)

        serializer = QuotationVersionUpdateSerializer(data=request.data, partial=True, context={"version": version})
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            version = update_quotation_version(
                user=request.user,
                version=version,
                validated_data=serializer.validated_data,
                request=request,
            )
        except (QuotationNotFoundError, QuotationVersionNotFoundError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidBoqItemError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except (FrozenVersionError, SupersededVersionError, QuotationStatusLockedError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True, "version": QuotationVersionSerializer(version).data})


class QuotationLineItemListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "quotations.view",
        "POST": "quotations.create",
    }

    def get(self, request, version_id):
        version = get_quotation_version(version_id, user=request.user)
        if version is None:
            return _error_response({"non_field_errors": ["Quotation version not found."]}, status.HTTP_404_NOT_FOUND)

        line_items = list_line_items(version_id=version_id, user=request.user)
        return Response(
            {
                "success": True,
                "line_items": QuotationLineItemSerializer(line_items, many=True).data,
            }
        )

    def post(self, request, version_id):
        version = get_quotation_version(version_id, user=request.user)
        if version is None:
            return _error_response({"non_field_errors": ["Quotation version not found."]}, status.HTTP_404_NOT_FOUND)

        if request.data.get("boq_item_id") is not None:
            serializer = BoqLineItemCreateSerializer(data=request.data)
        else:
            serializer = ManualLineItemCreateSerializer(data=request.data)

        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            if request.data.get("boq_item_id") is not None:
                line_item = add_boq_line_item(
                    user=request.user,
                    version=version,
                    boq_item_id=serializer.validated_data["boq_item_id"],
                    request=request,
                )
            else:
                data = serializer.validated_data
                line_item = add_manual_line_item(
                    user=request.user,
                    version=version,
                    description=data["description"],
                    quantity=data["quantity"],
                    unit=data["unit"],
                    rate=data["rate"],
                    request=request,
                )
        except InvalidBoqItemError as exc:
            return _error_response({"boq_item_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except (QuotationNotFoundError, QuotationVersionNotFoundError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except (FrozenVersionError, SupersededVersionError, QuotationStatusLockedError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response(
            {"success": True, "line_item": QuotationLineItemSerializer(line_item).data},
            status=status.HTTP_201_CREATED,
        )


class QuotationLineItemDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "quotations.view",
        "PATCH": "quotations.update",
        "PUT": "quotations.update",
        "DELETE": "quotations.delete",
    }

    def get(self, request, line_item_id, version_id=None):
        line_item = get_line_item(line_item_id, version_id=version_id, user=request.user)
        if line_item is None:
            return _error_response({"non_field_errors": ["Quotation line item not found."]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True, "line_item": QuotationLineItemSerializer(line_item).data})

    def patch(self, request, line_item_id, version_id=None):
        line_item = get_line_item(line_item_id, version_id=version_id, user=request.user)
        if line_item is None:
            return _error_response({"non_field_errors": ["Quotation line item not found."]}, status.HTTP_404_NOT_FOUND)

        serializer = LineItemUpdateSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            line_item = update_line_item(
                user=request.user,
                line_item=line_item,
                validated_data=serializer.validated_data,
                request=request,
            )
        except (QuotationNotFoundError, QuotationVersionNotFoundError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidBoqItemError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except (FrozenVersionError, SupersededVersionError, QuotationStatusLockedError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True, "line_item": QuotationLineItemSerializer(line_item).data})

    def put(self, request, line_item_id, version_id=None):
        return self.patch(request, line_item_id, version_id=version_id)

    def delete(self, request, line_item_id, version_id=None):
        line_item = get_line_item(line_item_id, version_id=version_id, user=request.user)
        if line_item is None:
            return _error_response({"non_field_errors": ["Quotation line item not found."]}, status.HTTP_404_NOT_FOUND)

        try:
            delete_line_item(user=request.user, line_item=line_item, request=request)
        except (QuotationNotFoundError, QuotationVersionNotFoundError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidBoqItemError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except (FrozenVersionError, SupersededVersionError, QuotationStatusLockedError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True, "message": "Line item deleted successfully."})


class QuotationVersionFreezeView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("quotations.freeze")]

    def post(self, request, version_id):
        version = get_quotation_version(version_id, user=request.user)
        if version is None:
            return _error_response({"non_field_errors": ["Quotation version not found."]}, status.HTTP_404_NOT_FOUND)

        try:
            version = freeze_quotation_version(user=request.user, version=version, request=request)
        except (QuotationNotFoundError, QuotationVersionNotFoundError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except (FrozenVersionError, SupersededVersionError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True, "version": QuotationVersionSerializer(version).data})


class QuotationGeneratePdfView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("quotations.generate_pdf")]

    def post(self, request, version_id):
        version = get_quotation_version(version_id, user=request.user)
        if version is None:
            return _error_response({"non_field_errors": ["Quotation version not found."]}, status.HTTP_404_NOT_FOUND)

        try:
            version = generate_quotation_version_pdf(
                user=request.user,
                version=version,
                request=request,
            )
        except (QuotationNotFoundError, QuotationVersionNotFoundError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except FrozenVersionError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except QuotationPdfUploadError as exc:
            return _error_response({"pdf": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True, "version": QuotationVersionSerializer(version).data})
