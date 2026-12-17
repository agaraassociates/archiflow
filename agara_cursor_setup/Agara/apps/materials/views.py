from django.http import HttpResponse
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import (
    CanPermanentlyDeleteRecords,
    IsAdminUser,
    IsStudioPermission,
    RequireActionPermission,
)
from apps.materials.selectors import (
    get_active_category,
    get_active_material,
    get_active_subcategory,
    list_categories,
    list_deleted_categories,
    list_deleted_materials,
    list_deleted_subcategories,
    list_materials,
    list_subcategories,
)
from apps.materials.serializers import (
    MaterialCategorySerializer,
    MaterialCategoryWriteSerializer,
    MaterialCreateSerializer,
    MaterialImportConfirmSerializer,
    MaterialImportPreviewSerializer,
    MaterialSerializer,
    MaterialSubcategoryCreateSerializer,
    MaterialSubcategorySerializer,
    MaterialSubcategoryUpdateSerializer,
    MaterialUpdateSerializer,
)
from apps.materials.excel_import import MaterialImportError
from apps.materials.services import (
    DeletionBlockedError,
    DuplicateNameError,
    InvalidCategoryError,
    InvalidSubcategoryError,
    MaterialAlreadyActiveError,
    MaterialCategoryAlreadyActiveError,
    MaterialCategoryNotDeletedError,
    MaterialCategoryNotFoundError,
    MaterialHardDeleteBlockedError,
    MaterialNotDeletedError,
    MaterialNotFoundError,
    MaterialSubcategoryAlreadyActiveError,
    MaterialSubcategoryNotDeletedError,
    MaterialSubcategoryNotFoundError,
    build_material_import_template,
    confirm_material_import,
    create_category,
    create_material,
    create_subcategory,
    permanent_delete_category,
    permanent_delete_material,
    permanent_delete_subcategory,
    preview_material_import,
    restore_category,
    restore_material,
    restore_subcategory,
    soft_delete_category,
    soft_delete_material,
    soft_delete_subcategory,
    update_category,
    update_material,
    update_subcategory,
)


class MaterialPagination(PageNumberPagination):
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


class MaterialCategoryListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "materials.view",
        "POST": "materials.create",
    }

    def get(self, request):
        queryset = list_categories(user=request.user)
        paginator = MaterialPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = MaterialCategorySerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = MaterialCategoryWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            category = create_category(
                user=request.user,
                name=serializer.validated_data["name"],
                request=request,
            )
        except DuplicateNameError as exc:
            return _error_response({"name": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        cat_data = MaterialCategorySerializer(category).data
        return Response(
            {"success": True, "category": cat_data, "data": cat_data},
            status=status.HTTP_201_CREATED,
        )


class MaterialCategoryDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "materials.view",
        "PATCH": "materials.update",
        "PUT": "materials.update",
        "DELETE": "materials.delete",
    }

    def get(self, request, category_id):
        category = get_active_category(category_id, user=request.user)
        if category is None:
            return _error_response({"non_field_errors": ["Material category not found."]}, status.HTTP_404_NOT_FOUND)
        cat_data = MaterialCategorySerializer(category).data
        return Response({"success": True, "category": cat_data, "data": cat_data})

    def patch(self, request, category_id):
        category = get_active_category(category_id, user=request.user)
        if category is None:
            return _error_response({"non_field_errors": ["Material category not found."]}, status.HTTP_404_NOT_FOUND)

        serializer = MaterialCategoryWriteSerializer(category, data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        if "name" not in serializer.validated_data:
            cat_data = MaterialCategorySerializer(category).data
            return Response({"success": True, "category": cat_data, "data": cat_data})

        try:
            category = update_category(
                user=request.user,
                category=category,
                name=serializer.validated_data["name"],
                request=request,
            )
        except MaterialCategoryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except DuplicateNameError as exc:
            return _error_response({"name": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        cat_data = MaterialCategorySerializer(category).data
        return Response({"success": True, "category": cat_data, "data": cat_data})

    def delete(self, request, category_id):
        category = get_active_category(category_id, user=request.user)
        if category is None:
            return _error_response({"non_field_errors": ["Material category not found."]}, status.HTTP_404_NOT_FOUND)

        try:
            soft_delete_category(user=request.user, category=category, request=request)
        except MaterialCategoryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except DeletionBlockedError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True}, status=status.HTTP_200_OK)


class MaterialCategoryDeletedListView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission(("materials.restore", "materials.delete"))]

    def get(self, request):
        queryset = list_deleted_categories(user=request.user)
        paginator = MaterialPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = MaterialCategorySerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class MaterialCategoryRestoreView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("materials.restore")]

    def post(self, request, category_id):
        try:
            category = restore_category(
                user=request.user,
                category_id=category_id,
                request=request,
            )
        except MaterialCategoryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (MaterialCategoryAlreadyActiveError, DuplicateNameError) as exc:
            field = "name" if isinstance(exc, DuplicateNameError) else "non_field_errors"
            return _error_response({field: [exc.message]}, status.HTTP_400_BAD_REQUEST)

        cat_data = MaterialCategorySerializer(category).data
        return Response({"success": True, "category": cat_data, "data": cat_data}, status=status.HTTP_200_OK)


class MaterialCategoryPermanentDeleteView(APIView):
    permission_classes = [IsAuthenticated, CanPermanentlyDeleteRecords]

    def delete(self, request, category_id):
        try:
            permanent_delete_category(
                user=request.user,
                category_id=category_id,
                request=request,
            )
        except MaterialCategoryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (MaterialCategoryNotDeletedError, DeletionBlockedError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True}, status=status.HTTP_200_OK)


class MaterialSubcategoryListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "materials.view",
        "POST": "materials.create",
    }

    def get(self, request):
        category_id = request.query_params.get("category") or request.query_params.get("categoryId")
        queryset = list_subcategories(category_id=category_id, user=request.user)
        paginator = MaterialPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = MaterialSubcategorySerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = MaterialSubcategoryCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            subcategory = create_subcategory(
                user=request.user,
                category=serializer.validated_data["category"],
                name=serializer.validated_data["name"],
                request=request,
            )
        except DuplicateNameError as exc:
            return _error_response({"name": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except (InvalidCategoryError, InvalidSubcategoryError) as exc:
            return _error_response({"category_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        sub_data = MaterialSubcategorySerializer(subcategory).data
        return Response(
            {"success": True, "subcategory": sub_data, "data": sub_data},
            status=status.HTTP_201_CREATED,
        )


class MaterialSubcategoryDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "materials.view",
        "PATCH": "materials.update",
        "PUT": "materials.update",
        "DELETE": "materials.delete",
    }

    def get(self, request, subcategory_id):
        subcategory = get_active_subcategory(subcategory_id, user=request.user)
        if subcategory is None:
            return _error_response({"non_field_errors": ["Material subcategory not found."]}, status.HTTP_404_NOT_FOUND)
        sub_data = MaterialSubcategorySerializer(subcategory).data
        return Response({"success": True, "subcategory": sub_data, "data": sub_data})

    def patch(self, request, subcategory_id):
        subcategory = get_active_subcategory(subcategory_id, user=request.user)
        if subcategory is None:
            return _error_response({"non_field_errors": ["Material subcategory not found."]}, status.HTTP_404_NOT_FOUND)

        serializer = MaterialSubcategoryUpdateSerializer(subcategory, data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            subcategory = update_subcategory(
                user=request.user,
                subcategory=subcategory,
                validated_data=serializer.validated_data,
                request=request,
            )
        except MaterialSubcategoryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (DuplicateNameError, InvalidSubcategoryError) as exc:
            field = "category_id" if isinstance(exc, InvalidSubcategoryError) else "name"
            return _error_response({field: [exc.message]}, status.HTTP_400_BAD_REQUEST)

        sub_data = MaterialSubcategorySerializer(subcategory).data
        return Response({"success": True, "subcategory": sub_data, "data": sub_data})

    def delete(self, request, subcategory_id):
        subcategory = get_active_subcategory(subcategory_id, user=request.user)
        if subcategory is None:
            return _error_response({"non_field_errors": ["Material subcategory not found."]}, status.HTTP_404_NOT_FOUND)

        try:
            soft_delete_subcategory(user=request.user, subcategory=subcategory, request=request)
        except MaterialSubcategoryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except DeletionBlockedError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True}, status=status.HTTP_200_OK)


class MaterialSubcategoryDeletedListView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission(("materials.restore", "materials.delete"))]

    def get(self, request):
        category_id = request.query_params.get("category") or request.query_params.get("categoryId")
        queryset = list_deleted_subcategories(category_id=category_id, user=request.user)
        paginator = MaterialPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = MaterialSubcategorySerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class MaterialSubcategoryRestoreView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("materials.restore")]

    def post(self, request, subcategory_id):
        try:
            subcategory = restore_subcategory(
                user=request.user,
                subcategory_id=subcategory_id,
                request=request,
            )
        except MaterialSubcategoryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (MaterialSubcategoryAlreadyActiveError, InvalidSubcategoryError, DuplicateNameError) as exc:
            field = "name" if isinstance(exc, DuplicateNameError) else "non_field_errors"
            return _error_response({field: [exc.message]}, status.HTTP_400_BAD_REQUEST)

        sub_data = MaterialSubcategorySerializer(subcategory).data
        return Response({"success": True, "subcategory": sub_data, "data": sub_data}, status=status.HTTP_200_OK)


class MaterialSubcategoryPermanentDeleteView(APIView):
    permission_classes = [IsAuthenticated, CanPermanentlyDeleteRecords]

    def delete(self, request, subcategory_id):
        try:
            permanent_delete_subcategory(
                user=request.user,
                subcategory_id=subcategory_id,
                request=request,
            )
        except MaterialSubcategoryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (MaterialSubcategoryNotDeletedError, DeletionBlockedError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True}, status=status.HTTP_200_OK)


class MaterialDeletedListView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission(("materials.restore", "materials.delete"))]

    def get(self, request):
        category_id = request.query_params.get("category") or request.query_params.get("categoryId")
        subcategory_id = request.query_params.get("subcategory") or request.query_params.get("subcategoryId")
        queryset = list_deleted_materials(
            search=request.query_params.get("search"),
            category_id=category_id,
            subcategory_id=subcategory_id,
            user=request.user,
        )
        paginator = MaterialPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = MaterialSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class MaterialListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "materials.view",
        "POST": "materials.create",
    }

    def get(self, request):
        category_id = request.query_params.get("category") or request.query_params.get("categoryId")
        subcategory_id = request.query_params.get("subcategory") or request.query_params.get("subcategoryId")
        queryset = list_materials(
            search=request.query_params.get("search"),
            category_id=category_id,
            subcategory_id=subcategory_id,
            user=request.user,
        )
        paginator = MaterialPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = MaterialSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = MaterialCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            material = create_material(
                user=request.user,
                validated_data=serializer.validated_data,
                request=request,
            )
        except InvalidSubcategoryError as exc:
            return _error_response({"subcategory_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        mat_data = MaterialSerializer(material).data
        return Response(
            {"success": True, "material": mat_data, "data": mat_data},
            status=status.HTTP_201_CREATED,
        )


class MaterialDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "materials.view",
        "PATCH": "materials.update",
        "PUT": "materials.update",
        "DELETE": "materials.delete",
    }

    def get(self, request, material_id):
        material = get_active_material(material_id, user=request.user)
        if material is None:
            return _error_response({"non_field_errors": ["Material not found."]}, status.HTTP_404_NOT_FOUND)
        mat_data = MaterialSerializer(material).data
        return Response({"success": True, "material": mat_data, "data": mat_data})

    def patch(self, request, material_id):
        material = get_active_material(material_id, user=request.user)
        if material is None:
            return _error_response({"non_field_errors": ["Material not found."]}, status.HTTP_404_NOT_FOUND)

        serializer = MaterialUpdateSerializer(material, data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            material = update_material(
                user=request.user,
                material=material,
                validated_data=serializer.validated_data,
                request=request,
            )
        except MaterialNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidSubcategoryError as exc:
            return _error_response({"subcategory_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        mat_data = MaterialSerializer(material).data
        return Response({"success": True, "material": mat_data, "data": mat_data})

    def delete(self, request, material_id):
        material = get_active_material(material_id, user=request.user)
        if material is None:
            return _error_response({"non_field_errors": ["Material not found."]}, status.HTTP_404_NOT_FOUND)

        try:
            soft_delete_material(user=request.user, material=material, request=request)
        except MaterialNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True}, status=status.HTTP_200_OK)


class MaterialRestoreView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("materials.restore")]

    def post(self, request, material_id):
        try:
            material = restore_material(
                user=request.user,
                material_id=material_id,
                request=request,
            )
        except MaterialNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except DuplicateNameError as exc:
            return _error_response({"name": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except MaterialAlreadyActiveError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidSubcategoryError as exc:
            return _error_response(
                {"subcategory_id": [exc.message], "non_field_errors": [exc.message]},
                status.HTTP_400_BAD_REQUEST,
            )

        mat_data = MaterialSerializer(material).data
        return Response({"success": True, "material": mat_data, "data": mat_data})


class MaterialPermanentDeleteView(APIView):
    permission_classes = [IsAuthenticated, CanPermanentlyDeleteRecords]

    def delete(self, request, material_id):
        try:
            permanent_delete_material(
                user=request.user,
                material_id=material_id,
                request=request,
            )
        except MaterialNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except (MaterialNotDeletedError, MaterialHardDeleteBlockedError) as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response({"success": True}, status=status.HTTP_200_OK)


class MaterialImportTemplateView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission(("materials.view", "materials.create"))]

    def get(self, request):
        buffer = build_material_import_template(user=request.user, request=request)
        response = HttpResponse(
            buffer.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="materials-import-template.xlsx"'
        return response


class MaterialImportPreviewView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission(("materials.create", "materials.update"))]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = MaterialImportPreviewSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            preview_data = preview_material_import(
                user=request.user,
                uploaded_file=serializer.validated_data["file"],
                request=request,
            )
        except MaterialImportError as exc:
            return _error_response(exc.errors, exc.status_code)

        return Response({"success": True, "data": preview_data}, status=status.HTTP_200_OK)


class MaterialImportConfirmView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission(("materials.create", "materials.update"))]
    parser_classes = [JSONParser]

    def post(self, request):
        serializer = MaterialImportConfirmSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            summary = confirm_material_import(
                user=request.user,
                preview_token=serializer.validated_data["preview_token"],
                rate_overrides=serializer.validated_data.get("rate_overrides"),
                request=request,
            )
        except MaterialImportError as exc:
            return _error_response(exc.errors, exc.status_code)

        return Response({"success": True, "data": summary}, status=status.HTTP_200_OK)
