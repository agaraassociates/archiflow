from decimal import Decimal

from rest_framework import serializers

from apps.materials.models import Material, MaterialCategory, MaterialSubcategory


class MaterialCategorySerializer(serializers.ModelSerializer):
    isDeleted = serializers.BooleanField(source="is_deleted", read_only=True)
    deletedAt = serializers.DateTimeField(source="deleted_at", read_only=True, allow_null=True)
    deletedBy = serializers.PrimaryKeyRelatedField(source="deleted_by", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = MaterialCategory
        fields = [
            "id",
            "name",
            "isDeleted",
            "deletedAt",
            "deletedBy",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields


class MaterialCategoryWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaterialCategory
        fields = ["name"]

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        return value


class MaterialSubcategorySerializer(serializers.ModelSerializer):
    category = MaterialCategorySerializer(read_only=True)
    categoryId = serializers.IntegerField(source="category.id", read_only=True)
    isDeleted = serializers.BooleanField(source="is_deleted", read_only=True)
    deletedAt = serializers.DateTimeField(source="deleted_at", read_only=True, allow_null=True)
    deletedBy = serializers.PrimaryKeyRelatedField(source="deleted_by", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = MaterialSubcategory
        fields = [
            "id",
            "category",
            "categoryId",
            "name",
            "isDeleted",
            "deletedAt",
            "deletedBy",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields


class MaterialSubcategoryCreateSerializer(serializers.ModelSerializer):
    category_id = serializers.PrimaryKeyRelatedField(
        source="category",
        queryset=MaterialCategory.objects.all(),
    )

    class Meta:
        model = MaterialSubcategory
        fields = ["category_id", "name"]

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "categoryId" in data and "category_id" not in data:
            data["category_id"] = data["categoryId"]
        return super().to_internal_value(data)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        return value


class MaterialSubcategoryUpdateSerializer(serializers.ModelSerializer):
    category_id = serializers.PrimaryKeyRelatedField(
        source="category",
        queryset=MaterialCategory.objects.all(),
        required=False,
    )

    class Meta:
        model = MaterialSubcategory
        fields = ["category_id", "name"]
        extra_kwargs = {"name": {"required": False}}

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "categoryId" in data and "category_id" not in data:
            data["category_id"] = data["categoryId"]
        return super().to_internal_value(data)

    def validate_name(self, value):
        if value is not None:
            value = value.strip()
            if not value:
                raise serializers.ValidationError("Name cannot be blank.")
        return value


class MaterialSerializer(serializers.ModelSerializer):
    subcategory = MaterialSubcategorySerializer(read_only=True)
    category = serializers.SerializerMethodField()
    categoryId = serializers.SerializerMethodField()
    subcategoryId = serializers.SerializerMethodField()
    currentPrice = serializers.SerializerMethodField()
    brand = serializers.SerializerMethodField()
    sku = serializers.SerializerMethodField()
    isDeleted = serializers.BooleanField(source="is_deleted", read_only=True)
    deletedAt = serializers.DateTimeField(source="deleted_at", read_only=True, allow_null=True)
    deletedBy = serializers.PrimaryKeyRelatedField(source="deleted_by", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = Material
        fields = [
            "id",
            "sku",
            "name",
            "unit",
            "rate",
            "currentPrice",
            "supplier",
            "brand",
            "category",
            "categoryId",
            "subcategory",
            "subcategoryId",
            "isDeleted",
            "deletedAt",
            "deletedBy",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields

    def get_category(self, obj):
        if obj.subcategory and obj.subcategory.category:
            return MaterialCategorySerializer(obj.subcategory.category).data
        return None

    def get_categoryId(self, obj):
        if obj.subcategory:
            return obj.subcategory.category_id
        return None

    def get_subcategoryId(self, obj):
        return obj.subcategory_id

    def get_currentPrice(self, obj):
        return float(obj.rate) if obj.rate is not None else 0.0

    def get_brand(self, obj):
        return obj.supplier or "Generic"

    def get_sku(self, obj):
        return f"MAT-{obj.pk:04d}"


class MaterialCreateSerializer(serializers.ModelSerializer):
    subcategory_id = serializers.PrimaryKeyRelatedField(
        source="subcategory",
        queryset=MaterialSubcategory.objects.all(),
        required=False,
    )

    class Meta:
        model = Material
        fields = ["subcategory_id", "name", "unit", "rate", "supplier"]

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "subcategoryId" in data and "subcategory_id" not in data:
            data["subcategory_id"] = data["subcategoryId"]
        if "currentPrice" in data and "rate" not in data:
            data["rate"] = data["currentPrice"]
        if "brand" in data and "supplier" not in data:
            data["supplier"] = data["brand"]
        return super().to_internal_value(data)

    def validate(self, attrs):
        if "subcategory" not in attrs:
            raise serializers.ValidationError({"subcategory_id": ["This field is required."]})
        return attrs

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        return value

    def validate_unit(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Unit is required.")
        return value

    def validate_rate(self, value):
        if value is None or value < Decimal("0"):
            raise serializers.ValidationError("Rate must be zero or greater.")
        return value


class MaterialUpdateSerializer(serializers.ModelSerializer):
    subcategory_id = serializers.PrimaryKeyRelatedField(
        source="subcategory",
        queryset=MaterialSubcategory.objects.all(),
        required=False,
    )

    class Meta:
        model = Material
        fields = ["subcategory_id", "name", "unit", "rate", "supplier"]
        extra_kwargs = {
            "name": {"required": False},
            "unit": {"required": False},
            "rate": {"required": False},
            "supplier": {"required": False},
        }

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "subcategoryId" in data and "subcategory_id" not in data:
            data["subcategory_id"] = data["subcategoryId"]
        if "currentPrice" in data and "rate" not in data:
            data["rate"] = data["currentPrice"]
        if "brand" in data and "supplier" not in data:
            data["supplier"] = data["brand"]
        return super().to_internal_value(data)

    def validate_name(self, value):
        if value is not None:
            value = value.strip()
            if not value:
                raise serializers.ValidationError("Name cannot be blank.")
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


class MaterialImportPreviewSerializer(serializers.Serializer):
    file = serializers.FileField()


class MaterialImportConfirmSerializer(serializers.Serializer):
    preview_token = serializers.CharField(trim_whitespace=True)
    rate_overrides = serializers.DictField(
        required=False,
        default=dict,
    )

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "previewToken" in data and "preview_token" not in data:
            data["preview_token"] = data["previewToken"]
        if "rateOverrides" in data and "rate_overrides" not in data:
            data["rate_overrides"] = data["rateOverrides"]
        return super().to_internal_value(data)
