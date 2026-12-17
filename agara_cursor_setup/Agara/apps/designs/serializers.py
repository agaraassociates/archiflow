from rest_framework import serializers

from apps.designs.constants import DesignStatus, DesignType
from apps.designs.models import Design
from apps.projects.models import Project
from apps.projects.serializers import ClientProjectSerializer, ProjectSerializer
from integrations.cloudinary.service import MAX_DESIGN_FILE_SIZE_BYTES


class DesignSerializer(serializers.ModelSerializer):
    project = ProjectSerializer(read_only=True)
    projectId = serializers.IntegerField(source="project_id", read_only=True)
    projectName = serializers.CharField(source="project.name", read_only=True)
    type = serializers.CharField(source="design_type", read_only=True)
    version = serializers.CharField(source="version_label", read_only=True)
    cloudinaryPublicId = serializers.CharField(source="cloudinary_public_id", read_only=True)
    secureUrl = serializers.URLField(source="secure_url", read_only=True)
    thumbnail = serializers.CharField(source="secure_url", read_only=True)
    resourceType = serializers.CharField(source="resource_type", read_only=True)
    originalFilename = serializers.CharField(source="original_filename", read_only=True)
    fileType = serializers.CharField(source="file_type", read_only=True)
    fileSize = serializers.IntegerField(source="file_size", read_only=True)
    uploadedBy = serializers.SerializerMethodField()
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)
    isDeleted = serializers.BooleanField(source="is_deleted", read_only=True)
    deletedAt = serializers.DateTimeField(source="deleted_at", read_only=True, allow_null=True)
    deletedBy = serializers.SerializerMethodField()

    class Meta:
        model = Design
        fields = [
            "id",
            "project",
            "projectId",
            "projectName",
            "name",
            "type",
            "status",
            "version",
            "cloudinaryPublicId",
            "secureUrl",
            "thumbnail",
            "resourceType",
            "originalFilename",
            "fileType",
            "fileSize",
            "uploadedBy",
            "createdAt",
            "updatedAt",
            "isDeleted",
            "deletedAt",
            "deletedBy",
        ]
        read_only_fields = fields

    def get_uploadedBy(self, obj):
        if obj.uploaded_by:
            return obj.uploaded_by.email or getattr(obj.uploaded_by, "get_full_name", lambda: "")() or str(obj.uploaded_by)
        return ""

    def get_deletedBy(self, obj):
        if not obj.deleted_by:
            return ""
        full_name = obj.deleted_by.get_full_name() if hasattr(obj.deleted_by, "get_full_name") else ""
        return full_name.strip() if full_name and full_name.strip() else (obj.deleted_by.email or str(obj.deleted_by))

class ClientDesignSerializer(serializers.ModelSerializer):
    """
    Client-safe design serializer.
    Nests sanitized ClientProjectSerializer, excludes internal uploadedBy,
    Cloudinary public ID, and deletion metadata.
    """
    project = ClientProjectSerializer(read_only=True)
    projectId = serializers.IntegerField(source="project_id", read_only=True)
    projectName = serializers.CharField(source="project.name", read_only=True)
    type = serializers.CharField(source="design_type", read_only=True)
    version = serializers.CharField(source="version_label", read_only=True)
    secureUrl = serializers.URLField(source="secure_url", read_only=True)
    thumbnail = serializers.CharField(source="secure_url", read_only=True)
    resourceType = serializers.CharField(source="resource_type", read_only=True)
    originalFilename = serializers.CharField(source="original_filename", read_only=True)
    fileType = serializers.CharField(source="file_type", read_only=True)
    fileSize = serializers.IntegerField(source="file_size", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = Design
        fields = [
            "id",
            "project",
            "projectId",
            "projectName",
            "name",
            "type",
            "status",
            "version",
            "secureUrl",
            "thumbnail",
            "resourceType",
            "originalFilename",
            "fileType",
            "fileSize",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields




class DesignCreateSerializer(serializers.Serializer):
    project_id = serializers.PrimaryKeyRelatedField(
        source="project",
        queryset=Project.objects.all(),
    )
    name = serializers.CharField(max_length=255)
    design_type = serializers.ChoiceField(choices=DesignType.CHOICES)
    status = serializers.ChoiceField(
        choices=DesignStatus.CHOICES,
        required=False,
        default=DesignStatus.DEFAULT,
    )
    version_label = serializers.CharField(
        max_length=64,
        required=False,
        allow_blank=True,
        default="",
    )
    file = serializers.FileField()

    def to_internal_value(self, data):
        if hasattr(data, "copy"):
            data = data.copy()
        else:
            data = dict(data)
        if "projectId" in data and "project_id" not in data:
            data["project_id"] = data["projectId"]
        if "type" in data and "design_type" not in data:
            data["design_type"] = data["type"]
        if "version" in data and "version_label" not in data:
            data["version_label"] = data["version"]
        return super().to_internal_value(data)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        return value

    def validate_version_label(self, value):
        return value.strip()

    def validate_file(self, value):
        if value is None:
            return value
        if getattr(value, "size", 0) <= 0:
            raise serializers.ValidationError("Uploaded file is empty.")
        if getattr(value, "size", 0) > MAX_DESIGN_FILE_SIZE_BYTES:
            raise serializers.ValidationError(
                "Uploaded file exceeds the maximum allowed size of 500 MB."
            )
        return value


class DesignUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255, required=False)
    design_type = serializers.ChoiceField(choices=DesignType.CHOICES, required=False)
    status = serializers.ChoiceField(choices=DesignStatus.CHOICES, required=False)
    version_label = serializers.CharField(max_length=64, required=False, allow_blank=True)
    file = serializers.FileField(required=False)

    def to_internal_value(self, data):
        if hasattr(data, "copy"):
            data = data.copy()
        else:
            data = dict(data)
        if "projectId" in data and "project_id" not in data:
            data["project_id"] = data["projectId"]
        if "type" in data and "design_type" not in data:
            data["design_type"] = data["type"]
        if "version" in data and "version_label" not in data:
            data["version_label"] = data["version"]
        return super().to_internal_value(data)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name cannot be blank.")
        return value

    def validate_version_label(self, value):
        return value.strip()

    def validate_file(self, value):
        if value is None:
            return value
        if getattr(value, "size", 0) <= 0:
            raise serializers.ValidationError("Uploaded file is empty.")
        if getattr(value, "size", 0) > MAX_DESIGN_FILE_SIZE_BYTES:
            raise serializers.ValidationError(
                "Uploaded file exceeds the maximum allowed size of 500 MB."
            )
        return value
