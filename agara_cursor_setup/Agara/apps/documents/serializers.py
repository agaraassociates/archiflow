from rest_framework import serializers

from apps.clients.models import Client
from apps.documents.constants import DeliveryType, DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.projects.models import Project
from integrations.cloudinary.service import (
    MAX_DOCUMENT_FILE_SIZE_BYTES,
    generate_expiring_document_url,
)


def format_file_size(size_in_bytes):
    if not size_in_bytes:
        return "—"
    if size_in_bytes >= 1024 * 1024 * 1024:
        val = size_in_bytes / (1024 * 1024 * 1024)
        return f"{val:.1f} GB" if val % 1 != 0 else f"{int(val)} GB"
    if size_in_bytes >= 1024 * 1024:
        val = size_in_bytes / (1024 * 1024)
        return f"{val:.1f} MB" if val % 1 != 0 else f"{int(val)} MB"
    if size_in_bytes >= 1024:
        val = round(size_in_bytes / 1024)
        return f"{val} KB"
    return f"{size_in_bytes} B"


class DocumentSerializer(serializers.ModelSerializer):
    projectId = serializers.SerializerMethodField()
    projectName = serializers.SerializerMethodField()
    clientId = serializers.SerializerMethodField()
    type = serializers.CharField(source="document_type", read_only=True)
    isInternal = serializers.BooleanField(source="is_internal", read_only=True)
    size = serializers.SerializerMethodField()
    uploadedBy = serializers.SerializerMethodField()
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)
    fileUrl = serializers.SerializerMethodField()
    isDeleted = serializers.BooleanField(source="is_deleted", read_only=True)
    deletedAt = serializers.DateTimeField(source="deleted_at", read_only=True)
    deletedBy = serializers.SerializerMethodField()
    fileAvailable = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "projectId",
            "projectName",
            "clientId",
            "name",
            "type",
            "status",
            "isInternal",
            "size",
            "uploadedBy",
            "createdAt",
            "updatedAt",
            "fileUrl",
            "isDeleted",
            "deletedAt",
            "deletedBy",
            "fileAvailable",
        ]
        read_only_fields = fields

    def get_projectId(self, obj):
        return obj.project_id

    def get_projectName(self, obj):
        return obj.project.name if obj.project else None

    def get_clientId(self, obj):
        return obj.client_id

    def get_size(self, obj):
        return format_file_size(obj.file_size)

    def get_uploadedBy(self, obj):
        if not obj.uploaded_by:
            return ""
        full_name = obj.uploaded_by.get_full_name() if hasattr(obj.uploaded_by, "get_full_name") else ""
        return full_name.strip() if full_name and full_name.strip() else (obj.uploaded_by.email or "")

    def _can_expose_report_file(self, obj):
        if getattr(obj, "document_type", None) != DocumentType.REPORT:
            return True
        request = self.context.get("request")
        user = self.context.get("user") or getattr(request, "user", None)
        from apps.dashboard.selectors import has_finance_access

        return has_finance_access(user)

    def get_fileUrl(self, obj):
        if not self._can_expose_report_file(obj):
            return None
        if getattr(obj, "_file_available", None) is False:
            return None
        delivery_type = getattr(obj, "delivery_type", DeliveryType.UPLOAD)
        if delivery_type == DeliveryType.AUTHENTICATED:
            signed_url = generate_expiring_document_url(
                public_id=obj.cloudinary_public_id,
                resource_type=obj.resource_type,
                delivery_type=delivery_type,
                original_filename=obj.original_filename,
                ttl_seconds=1800,
            )
            if signed_url:
                return signed_url
        return obj.secure_url

    def get_fileAvailable(self, obj):
        if not self._can_expose_report_file(obj):
            return False
        cached = getattr(obj, "_file_available", None)
        if cached is not None:
            return cached
        return bool(obj.secure_url)

    def get_deletedBy(self, obj):
        if not obj.deleted_by:
            return ""
        full_name = obj.deleted_by.get_full_name() if hasattr(obj.deleted_by, "get_full_name") else ""
        return full_name.strip() if full_name and full_name.strip() else (obj.deleted_by.email or "")


class ClientDocumentSerializer(serializers.ModelSerializer):
    """
    Client-safe document serializer.
    Excludes internal uploadedBy email, deletion status, and administrative metadata.
    """
    projectId = serializers.SerializerMethodField()
    projectName = serializers.SerializerMethodField()
    clientId = serializers.SerializerMethodField()
    type = serializers.CharField(source="document_type", read_only=True)
    isInternal = serializers.BooleanField(source="is_internal", read_only=True)
    size = serializers.SerializerMethodField()
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)
    fileUrl = serializers.SerializerMethodField()
    fileAvailable = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "projectId",
            "projectName",
            "clientId",
            "name",
            "type",
            "status",
            "isInternal",
            "size",
            "createdAt",
            "updatedAt",
            "fileUrl",
            "fileAvailable",
        ]
        read_only_fields = fields

    def get_projectId(self, obj):
        return obj.project_id

    def get_projectName(self, obj):
        return obj.project.name if obj.project else None

    def get_clientId(self, obj):
        return obj.client_id

    def get_size(self, obj):
        return format_file_size(obj.file_size)

    def get_fileUrl(self, obj):
        if getattr(obj, "_file_available", None) is False:
            return None
        if (
            getattr(obj, "is_internal", False)
            or getattr(obj, "is_deleted", False)
            or getattr(obj, "document_type", None) == DocumentType.REPORT
        ):
            return None
        delivery_type = getattr(obj, "delivery_type", DeliveryType.UPLOAD)
        if delivery_type == DeliveryType.AUTHENTICATED:
            signed_url = generate_expiring_document_url(
                public_id=obj.cloudinary_public_id,
                resource_type=obj.resource_type,
                delivery_type=delivery_type,
                original_filename=obj.original_filename,
                ttl_seconds=1800,
            )
            if signed_url:
                return signed_url
        return obj.secure_url

    def get_fileAvailable(self, obj):
        if getattr(obj, "document_type", None) == DocumentType.REPORT:
            return False
        cached = getattr(obj, "_file_available", None)
        if cached is not None:
            return cached
        return bool(obj.secure_url)


class DocumentCreateSerializer(serializers.Serializer):
    client_id = serializers.PrimaryKeyRelatedField(
        source="client",
        queryset=Client.objects.all(),
        required=False,
    )
    project_id = serializers.PrimaryKeyRelatedField(
        source="project",
        queryset=Project.objects.all(),
        required=False,
        allow_null=True,
    )
    name = serializers.CharField(max_length=255)
    document_type = serializers.ChoiceField(choices=DocumentType.CHOICES)
    status = serializers.ChoiceField(
        choices=DocumentStatus.CHOICES,
        required=False,
        default=DocumentStatus.DEFAULT,
    )
    is_internal = serializers.BooleanField(required=False, default=True)
    file = serializers.FileField(
        allow_empty_file=True,
        error_messages={"empty": "Uploaded file is empty."},
    )

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "projectId" in data and "project_id" not in data:
            data["project_id"] = data["projectId"]
        if "clientId" in data and "client_id" not in data:
            data["client_id"] = data["clientId"]
        if "type" in data and "document_type" not in data:
            data["document_type"] = data["type"]
        if "isInternal" in data and "is_internal" not in data:
            data["is_internal"] = data["isInternal"]
        return super().to_internal_value(data)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        return value

    def validate_file(self, value):
        if value is None:
            return value
        if getattr(value, "size", 0) <= 0:
            raise serializers.ValidationError("Uploaded file is empty.")
        if getattr(value, "size", 0) > MAX_DOCUMENT_FILE_SIZE_BYTES:
            raise serializers.ValidationError(
                "Uploaded file exceeds the maximum allowed size of 500 MB."
            )
        return value

    def validate(self, attrs):
        project = attrs.get("project")
        client = attrs.get("client")

        if project is not None:
            if client is None:
                attrs["client"] = project.client
                client = project.client
            elif project.client_id != client.pk:
                raise serializers.ValidationError(
                    {"project_id": ["Project must belong to the selected client."]}
                )

        if client is None:
            raise serializers.ValidationError(
                {"client_id": ["Client is required when project is not specified."]}
            )

        return attrs


class DocumentUpdateSerializer(serializers.Serializer):
    client_id = serializers.PrimaryKeyRelatedField(
        source="client",
        queryset=Client.objects.all(),
        required=False,
    )
    project_id = serializers.PrimaryKeyRelatedField(
        source="project",
        queryset=Project.objects.all(),
        required=False,
        allow_null=True,
    )
    name = serializers.CharField(max_length=255, required=False)
    document_type = serializers.ChoiceField(choices=DocumentType.CHOICES, required=False)
    status = serializers.ChoiceField(choices=DocumentStatus.CHOICES, required=False)
    is_internal = serializers.BooleanField(required=False)
    file = serializers.FileField(
        required=False,
        allow_empty_file=True,
        error_messages={"empty": "Uploaded file is empty."},
    )

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "projectId" in data and "project_id" not in data:
            data["project_id"] = data["projectId"]
        if "clientId" in data and "client_id" not in data:
            data["client_id"] = data["clientId"]
        if "type" in data and "document_type" not in data:
            data["document_type"] = data["type"]
        if "isInternal" in data and "is_internal" not in data:
            data["is_internal"] = data["isInternal"]
        return super().to_internal_value(data)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name cannot be blank.")
        return value

    def validate_file(self, value):
        if value is None:
            return value
        if getattr(value, "size", 0) <= 0:
            raise serializers.ValidationError("Uploaded file is empty.")
        if getattr(value, "size", 0) > MAX_DOCUMENT_FILE_SIZE_BYTES:
            raise serializers.ValidationError(
                "Uploaded file exceeds the maximum allowed size of 500 MB."
            )
        return value

    def validate(self, attrs):
        document = self.context.get("document")
        client = attrs.get("client")
        project = attrs.get("project", serializers.empty)

        if client is None and document is not None:
            client = document.client
        if project is serializers.empty and document is not None:
            project = document.project
        elif project is serializers.empty:
            project = None

        if client is not None and project is not None and project.client_id != client.pk:
            raise serializers.ValidationError(
                {"project_id": ["Project must belong to the selected client."]}
            )
        return attrs
