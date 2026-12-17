from decimal import Decimal

from rest_framework import serializers

from apps.boq.models import BOQ, BOQCategory, BOQFloorArea, BOQItem
from apps.boq.selectors import _calculate_boq_total, _calculate_category_total, _calculate_floor_area_total
from apps.materials.models import Material
from apps.materials.serializers import MaterialSerializer
from apps.projects.models import Project


class BOQSerializer(serializers.ModelSerializer):
    projectId = serializers.IntegerField(source="project.id", read_only=True)
    projectName = serializers.CharField(source="project.name", read_only=True)
    projectType = serializers.CharField(source="project.type", read_only=True)
    title = serializers.CharField(source="__str__", read_only=True)
    total = serializers.SerializerMethodField()
    grandTotal = serializers.SerializerMethodField()
    items = serializers.SerializerMethodField()
    isDeleted = serializers.BooleanField(source="is_deleted", read_only=True)
    deletedAt = serializers.DateTimeField(source="deleted_at", read_only=True)
    deletedBy = serializers.PrimaryKeyRelatedField(source="deleted_by", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = BOQ
        fields = [
            "id",
            "title",
            "projectId",
            "projectName",
            "projectType",
            "total",
            "grandTotal",
            "items",
            "isDeleted",
            "deletedAt",
            "deletedBy",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields

    def get_total(self, obj):
        return f"{_calculate_boq_total(obj.pk, include_deleted_boq=bool(obj.is_deleted)):.2f}"

    def get_grandTotal(self, obj):
        return float(_calculate_boq_total(obj.pk, include_deleted_boq=bool(obj.is_deleted)))

    def get_items(self, obj):
        items_qs = BOQItem.objects.filter(
            is_deleted=False,
            category__is_deleted=False,
            category__floor_area__is_deleted=False,
            category__floor_area__boq=obj,
        ).select_related(
            "material",
            "material__subcategory",
            "material__subcategory__category",
            "category",
            "category__floor_area",
        )
        return BOQItemSerializer(items_qs, many=True).data


class BOQNestedItemInputSerializer(serializers.Serializer):
    material_id = serializers.PrimaryKeyRelatedField(
        source="material",
        queryset=Material.all_objects.all(),
    )
    quantity = serializers.DecimalField(max_digits=12, decimal_places=2)
    unit = serializers.CharField(max_length=32, required=False, allow_blank=True)
    rate = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        allow_null=True,
    )
    room = serializers.CharField(max_length=255, required=False, allow_blank=True, default="General")
    category_name = serializers.CharField(max_length=255, required=False, allow_blank=True, default="General")

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "materialId" in data and "material_id" not in data:
            data["material_id"] = data["materialId"]
        if "categoryName" in data and "category_name" not in data:
            data["category_name"] = data["categoryName"]
        elif "category" in data and "category_name" not in data:
            cat = data["category"]
            if isinstance(cat, str):
                data["category_name"] = cat
            elif isinstance(cat, dict) and "name" in cat:
                data["category_name"] = cat["name"]
        return super().to_internal_value(data)

    def validate_material_id(self, material):
        if material.is_deleted:
            raise serializers.ValidationError("A valid active material is required.")
        return material

    def validate_quantity(self, value):
        if value <= Decimal("0"):
            raise serializers.ValidationError("Quantity must be greater than zero.")
        return value

    def validate_unit(self, value):
        if value is not None:
            value = value.strip()
        return value

    def validate_rate(self, value):
        if value is not None and value < Decimal("0"):
            raise serializers.ValidationError("Rate must be zero or greater.")
        return value

    def validate_room(self, value):
        value = (value or "").strip()
        return value if value else "General"

    def validate_category_name(self, value):
        value = (value or "").strip()
        return value if value else "General"


class BOQCreateSerializer(serializers.Serializer):
    project_id = serializers.PrimaryKeyRelatedField(
        source="project",
        queryset=Project.objects.all(),
    )
    title = serializers.CharField(max_length=255, required=False, allow_blank=True)
    project_type = serializers.CharField(max_length=64, required=False, allow_blank=True)
    takeoff_snapshot = serializers.DictField(required=False, allow_null=True)
    items = BOQNestedItemInputSerializer(many=True, required=False, default=list)

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "projectId" in data and "project_id" not in data:
            data["project_id"] = data["projectId"]
        if "projectType" in data and "project_type" not in data:
            data["project_type"] = data["projectType"]
        if "takeoffSnapshot" in data and "takeoff_snapshot" not in data:
            data["takeoff_snapshot"] = data["takeoffSnapshot"]
        return super().to_internal_value(data)


class BOQFloorAreaSerializer(serializers.ModelSerializer):
    total = serializers.SerializerMethodField()
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = BOQFloorArea
        fields = ["id", "boq", "name", "total", "createdAt", "updatedAt"]
        read_only_fields = ["id", "boq", "total", "createdAt", "updatedAt"]

    def get_total(self, obj):
        return f"{_calculate_floor_area_total(obj.pk):.2f}"


class BOQFloorAreaWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        return value


class BOQCategorySerializer(serializers.ModelSerializer):
    total = serializers.SerializerMethodField()
    floorArea = serializers.PrimaryKeyRelatedField(source="floor_area", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = BOQCategory
        fields = ["id", "floorArea", "name", "total", "createdAt", "updatedAt"]
        read_only_fields = ["id", "floorArea", "total", "createdAt", "updatedAt"]

    def get_total(self, obj):
        return f"{_calculate_category_total(obj.pk):.2f}"


class BOQCategoryWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        return value


class BOQItemSerializer(serializers.ModelSerializer):
    material = MaterialSerializer(read_only=True)
    materialId = serializers.IntegerField(source="material.id", read_only=True)
    item = serializers.CharField(source="material.name", read_only=True)
    sku = serializers.SerializerMethodField()
    room = serializers.CharField(source="category.floor_area.name", read_only=True)
    categoryName = serializers.CharField(source="category.name", read_only=True)
    total = serializers.DecimalField(source="amount", max_digits=14, decimal_places=2, read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = BOQItem
        fields = [
            "id",
            "category",
            "categoryName",
            "room",
            "item",
            "sku",
            "material",
            "materialId",
            "quantity",
            "unit",
            "rate",
            "amount",
            "total",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields

    def get_sku(self, obj):
        if obj.material_id:
            return f"MAT-{obj.material_id:04d}"
        return ""


class BOQItemCreateSerializer(serializers.Serializer):
    material_id = serializers.PrimaryKeyRelatedField(
        source="material",
        queryset=Material.objects.all(),
    )
    quantity = serializers.DecimalField(max_digits=12, decimal_places=2)
    unit = serializers.CharField(max_length=32)
    rate = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        allow_null=True,
    )

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "materialId" in data and "material_id" not in data:
            data["material_id"] = data["materialId"]
        return super().to_internal_value(data)

    def validate_quantity(self, value):
        if value <= Decimal("0"):
            raise serializers.ValidationError("Quantity must be greater than zero.")
        return value

    def validate_unit(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Unit is required.")
        return value

    def validate_rate(self, value):
        if value is not None and value < Decimal("0"):
            raise serializers.ValidationError("Rate must be zero or greater.")
        return value

    def validate(self, attrs):
        if "amount" in self.initial_data:
            raise serializers.ValidationError({"amount": ["Client-provided amount is not allowed."]})
        return attrs


class BOQItemUpdateSerializer(serializers.Serializer):
    material_id = serializers.PrimaryKeyRelatedField(
        source="material",
        queryset=Material.objects.all(),
        required=False,
    )
    quantity = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
    )
    unit = serializers.CharField(max_length=32, required=False)
    rate = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
    )

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "materialId" in data and "material_id" not in data:
            data["material_id"] = data["materialId"]
        return super().to_internal_value(data)

    def validate_quantity(self, value):
        if value is not None and value <= Decimal("0"):
            raise serializers.ValidationError("Quantity must be greater than zero.")
        return value

    def validate_unit(self, value):
        if value is not None:
            value = value.strip()
            if not value:
                raise serializers.ValidationError("Unit cannot be blank.")
        return value

    def validate_rate(self, value):
        if value is not None and value < Decimal("0"):
            raise serializers.ValidationError("Rate must be zero or greater.")
        return value

    def validate(self, attrs):
        if "amount" in self.initial_data:
            raise serializers.ValidationError({"amount": ["Client-provided amount is not allowed."]})
        return attrs
