from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.boq.selectors import (
    get_active_boq,
    get_active_category,
    get_active_floor_area,
    get_active_item,
    get_active_project,
    list_boqs,
    list_categories,
    list_deleted_boqs,
    list_floor_areas,
    list_items,
)
from apps.boq.serializers import (
    BOQCategorySerializer,
    BOQCategoryWriteSerializer,
    BOQCreateSerializer,
    BOQFloorAreaSerializer,
    BOQFloorAreaWriteSerializer,
    BOQItemCreateSerializer,
    BOQItemSerializer,
    BOQItemUpdateSerializer,
    BOQSerializer,
)
from apps.boq.services import (
    BoqAlreadyActiveError,
    BoqCategoryNotFoundError,
    BoqFloorAreaNotFoundError,
    BoqItemNotFoundError,
    BoqNotDeletedError,
    BoqNotFoundError,
    BoqPermanentDeleteBlockedError,
    InvalidMaterialError,
    InvalidParentError,
    InvalidProjectError,
    create_boq,
    create_boq_item,
    create_category,
    create_floor_area,
    permanent_delete_boq,
    restore_boq,
    soft_delete_boq,
    soft_delete_boq_item,
    soft_delete_category,
    soft_delete_floor_area,
    update_boq_item,
    update_category,
    update_floor_area,
)
from apps.core.permissions import (
    CanPermanentlyDeleteRecords,
    IsAdminUser,
    IsStudioPermission,
    RequireActionPermission,
)


class BoqPagination(PageNumberPagination):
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


def _parse_boq_filter_ids(request):
    """Parse optional integer `project_id`/`projectId` and `client_id`/`clientId` query filters."""
    project_id = request.query_params.get("project_id") or request.query_params.get("projectId")
    client_id = request.query_params.get("client_id") or request.query_params.get("clientId")

    if project_id is not None:
        try:
            project_id = int(project_id)
        except (TypeError, ValueError):
            return None, _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)

    if client_id is not None:
        try:
            client_id = int(client_id)
        except (TypeError, ValueError):
            return None, _error_response({"client_id": ["Invalid client ID."]}, status.HTTP_400_BAD_REQUEST)

    return (project_id, client_id), None


class ProjectBoqListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "boq.view",
        "POST": "boq.create",
    }

    def get(self, request, project_id):
        if get_active_project(project_id, user=request.user) is None:
            return _error_response({"non_field_errors": ["Project not found."]}, status.HTTP_404_NOT_FOUND)
        queryset = list_boqs(project_id=project_id, user=request.user)
        paginator = BoqPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = BOQSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request, project_id):
        project = get_active_project(project_id, user=request.user)
        if project is None:
            return _error_response({"non_field_errors": ["Project not found."]}, status.HTTP_404_NOT_FOUND)
        items_data = None
        if request.data and "items" in request.data:
            serializer = BOQCreateSerializer(data={"project_id": project.pk, **request.data})
            if not serializer.is_valid():
                return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)
            items_data = serializer.validated_data.get("items")
        try:
            boq = create_boq(
                user=request.user,
                project=project,
                items_data=items_data,
                request=request,
            )
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidMaterialError as exc:
            return _error_response({"material_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidParentError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        boq_data = BOQSerializer(boq).data
        return Response(
            {"success": True, "data": boq_data},
            status=status.HTTP_201_CREATED,
        )


class ProjectBoqFloorListView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("boq.view")]

    def get(self, request, project_id):
        if get_active_project(project_id, user=request.user) is None:
            return _error_response({"non_field_errors": ["Project not found."]}, status.HTTP_404_NOT_FOUND)
        queryset = list_floor_areas(project_id=project_id, user=request.user)
        paginator = BoqPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = BOQFloorAreaSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class BoqListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "boq.view",
        "POST": "boq.create",
    }

    def get(self, request):
        filters, error_resp = _parse_boq_filter_ids(request)
        if error_resp is not None:
            return error_resp
        project_id, client_id = filters
        queryset = list_boqs(project_id=project_id, client_id=client_id, user=request.user)
        paginator = BoqPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = BOQSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = BOQCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)
        try:
            boq = create_boq(
                user=request.user,
                project=serializer.validated_data["project"],
                items_data=serializer.validated_data.get("items"),
                request=request,
            )
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidMaterialError as exc:
            return _error_response({"material_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidParentError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        boq_data = BOQSerializer(boq).data
        return Response(
            {"success": True, "data": boq_data},
            status=status.HTTP_201_CREATED,
        )


class BoqDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "boq.view",
        "DELETE": "boq.delete",
    }

    def get(self, request, boq_id):
        boq = get_active_boq(boq_id, user=request.user)
        if boq is None:
            return _error_response({"non_field_errors": ["BOQ not found."]}, status.HTTP_404_NOT_FOUND)
        boq_data = BOQSerializer(boq).data
        return Response({"success": True, "data": boq_data})

    def delete(self, request, boq_id):
        boq = get_active_boq(boq_id, user=request.user)
        if boq is None:
            return _error_response({"non_field_errors": ["BOQ not found."]}, status.HTTP_404_NOT_FOUND)
        try:
            soft_delete_boq(user=request.user, boq=boq, request=request)
        except BoqNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True}, status=status.HTTP_200_OK)


class BoqDeletedListView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission(("boq.restore", "boq.delete"))]

    def get(self, request):
        filters, error_resp = _parse_boq_filter_ids(request)
        if error_resp is not None:
            return error_resp
        project_id, client_id = filters

        queryset = list_deleted_boqs(project_id=project_id, client_id=client_id, user=request.user)
        paginator = BoqPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = BOQSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class BoqRestoreView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("boq.restore")]

    def post(self, request, boq_id):
        try:
            boq = restore_boq(user=request.user, boq_id=boq_id, request=request)
        except BoqNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (BoqAlreadyActiveError, InvalidProjectError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        serializer = BOQSerializer(boq)
        return Response({"success": True, "data": serializer.data}, status=status.HTTP_200_OK)


class BoqPermanentDeleteView(APIView):
    permission_classes = [IsAuthenticated, CanPermanentlyDeleteRecords]

    def delete(self, request, boq_id):
        try:
            permanent_delete_boq(user=request.user, boq_id=boq_id, request=request)
        except BoqNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (BoqNotDeletedError, BoqPermanentDeleteBlockedError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True}, status=status.HTTP_200_OK)


class BoqFloorAreaListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "boq.view",
        "POST": "boq.create",
    }

    def get(self, request, boq_id):
        if get_active_boq(boq_id, user=request.user) is None:
            return _error_response({"non_field_errors": ["BOQ not found."]}, status.HTTP_404_NOT_FOUND)
        queryset = list_floor_areas(boq_id=boq_id, user=request.user)
        paginator = BoqPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = BOQFloorAreaSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request, boq_id):
        boq = get_active_boq(boq_id, user=request.user)
        if boq is None:
            return _error_response({"non_field_errors": ["BOQ not found."]}, status.HTTP_404_NOT_FOUND)
        serializer = BOQFloorAreaWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)
        try:
            floor_area = create_floor_area(
                user=request.user,
                boq=boq,
                name=serializer.validated_data["name"],
                request=request,
            )
        except (InvalidProjectError, InvalidParentError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        floor_data = BOQFloorAreaSerializer(floor_area).data
        return Response(
            {"success": True, "data": floor_data},
            status=status.HTTP_201_CREATED,
        )


class BoqFloorAreaDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "boq.view",
        "PATCH": "boq.update",
        "PUT": "boq.update",
        "DELETE": "boq.delete",
    }

    def get(self, request, floor_id):
        floor_area = get_active_floor_area(floor_id, user=request.user)
        if floor_area is None:
            return _error_response({"non_field_errors": ["BOQ floor/area not found."]}, status.HTTP_404_NOT_FOUND)
        floor_data = BOQFloorAreaSerializer(floor_area).data
        return Response({"success": True, "data": floor_data})

    def patch(self, request, floor_id):
        floor_area = get_active_floor_area(floor_id, user=request.user)
        if floor_area is None:
            return _error_response({"non_field_errors": ["BOQ floor/area not found."]}, status.HTTP_404_NOT_FOUND)
        serializer = BOQFloorAreaWriteSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)
        try:
            floor_area = update_floor_area(
                user=request.user,
                floor_area=floor_area,
                name=serializer.validated_data["name"],
                request=request,
            )
        except BoqFloorAreaNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidParentError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        floor_data = BOQFloorAreaSerializer(floor_area).data
        return Response({"success": True, "data": floor_data})

    def delete(self, request, floor_id):
        floor_area = get_active_floor_area(floor_id, user=request.user)
        if floor_area is None:
            return _error_response({"non_field_errors": ["BOQ floor/area not found."]}, status.HTTP_404_NOT_FOUND)
        try:
            soft_delete_floor_area(user=request.user, floor_area=floor_area, request=request)
        except BoqFloorAreaNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True}, status=status.HTTP_200_OK)


class BoqCategoryListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "boq.view",
        "POST": "boq.create",
    }

    def get(self, request, floor_id):
        if get_active_floor_area(floor_id, user=request.user) is None:
            return _error_response({"non_field_errors": ["BOQ floor/area not found."]}, status.HTTP_404_NOT_FOUND)
        queryset = list_categories(floor_area_id=floor_id, user=request.user)
        paginator = BoqPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = BOQCategorySerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request, floor_id):
        floor_area = get_active_floor_area(floor_id, user=request.user)
        if floor_area is None:
            return _error_response({"non_field_errors": ["BOQ floor/area not found."]}, status.HTTP_404_NOT_FOUND)
        serializer = BOQCategoryWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)
        try:
            category = create_category(
                user=request.user,
                floor_area=floor_area,
                name=serializer.validated_data["name"],
                request=request,
            )
        except InvalidParentError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        cat_data = BOQCategorySerializer(category).data
        return Response(
            {"success": True, "data": cat_data},
            status=status.HTTP_201_CREATED,
        )


class BoqCategoryDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "boq.view",
        "PATCH": "boq.update",
        "PUT": "boq.update",
        "DELETE": "boq.delete",
    }

    def get(self, request, category_id):
        category = get_active_category(category_id, user=request.user)
        if category is None:
            return _error_response({"non_field_errors": ["BOQ category not found."]}, status.HTTP_404_NOT_FOUND)
        cat_data = BOQCategorySerializer(category).data
        return Response({"success": True, "data": cat_data})

    def patch(self, request, category_id):
        category = get_active_category(category_id, user=request.user)
        if category is None:
            return _error_response({"non_field_errors": ["BOQ category not found."]}, status.HTTP_404_NOT_FOUND)
        serializer = BOQCategoryWriteSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)
        try:
            category = update_category(
                user=request.user,
                category=category,
                name=serializer.validated_data["name"],
                request=request,
            )
        except BoqCategoryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidParentError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        cat_data = BOQCategorySerializer(category).data
        return Response({"success": True, "data": cat_data})

    def delete(self, request, category_id):
        category = get_active_category(category_id, user=request.user)
        if category is None:
            return _error_response({"non_field_errors": ["BOQ category not found."]}, status.HTTP_404_NOT_FOUND)
        try:
            soft_delete_category(user=request.user, category=category, request=request)
        except BoqCategoryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True}, status=status.HTTP_200_OK)


class BoqItemListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "boq.view",
        "POST": "boq.create",
    }

    def get(self, request, category_id):
        if get_active_category(category_id, user=request.user) is None:
            return _error_response({"non_field_errors": ["BOQ category not found."]}, status.HTTP_404_NOT_FOUND)
        queryset = list_items(category_id=category_id, user=request.user)
        paginator = BoqPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = BOQItemSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request, category_id):
        category = get_active_category(category_id, user=request.user)
        if category is None:
            return _error_response({"non_field_errors": ["BOQ category not found."]}, status.HTTP_404_NOT_FOUND)
        serializer = BOQItemCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)
        data = serializer.validated_data
        try:
            item = create_boq_item(
                user=request.user,
                category=category,
                material=data["material"],
                quantity=data["quantity"],
                unit=data["unit"],
                rate=data.get("rate"),
                request=request,
            )
        except (InvalidMaterialError, InvalidParentError) as exc:
            field = "material_id" if isinstance(exc, InvalidMaterialError) else "non_field_errors"
            return _error_response({field: [exc.message]}, status.HTTP_400_BAD_REQUEST)
        item_data = BOQItemSerializer(item).data
        return Response({"success": True, "data": item_data}, status=status.HTTP_201_CREATED)


class BoqItemDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "boq.view",
        "PATCH": "boq.update",
        "PUT": "boq.update",
        "DELETE": "boq.delete",
    }

    def get(self, request, item_id):
        item = get_active_item(item_id, user=request.user)
        if item is None:
            return _error_response({"non_field_errors": ["BOQ item not found."]}, status.HTTP_404_NOT_FOUND)
        item_data = BOQItemSerializer(item).data
        return Response({"success": True, "data": item_data})

    def patch(self, request, item_id):
        item = get_active_item(item_id, user=request.user)
        if item is None:
            return _error_response({"non_field_errors": ["BOQ item not found."]}, status.HTTP_404_NOT_FOUND)
        serializer = BOQItemUpdateSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)
        try:
            item = update_boq_item(
                user=request.user,
                item=item,
                validated_data=serializer.validated_data,
                request=request,
            )
        except BoqItemNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidMaterialError as exc:
            return _error_response({"material_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidParentError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        item_data = BOQItemSerializer(item).data
        return Response({"success": True, "data": item_data})

    def delete(self, request, item_id):
        item = get_active_item(item_id, user=request.user)
        if item is None:
            return _error_response({"non_field_errors": ["BOQ item not found."]}, status.HTTP_404_NOT_FOUND)
        try:
            soft_delete_boq_item(user=request.user, item=item, request=request)
        except BoqItemNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True}, status=status.HTTP_200_OK)
