from decimal import Decimal

from rest_framework import serializers

from apps.boq.models import BOQItem
from apps.projects.models import Project
from apps.projects.serializers import ProjectSerializer
from apps.quotations.constants import QuotationStatus
from apps.quotations.models import Quotation, QuotationLineItem, QuotationVersion


class QuotationLineItemSerializer(serializers.ModelSerializer):
    boqItem = serializers.PrimaryKeyRelatedField(source="boq_item", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)

    class Meta:
        model = QuotationLineItem
        fields = [
            "id",
            "source",
            "boqItem",
            "description",
            "quantity",
            "unit",
            "rate",
            "amount",
            "createdAt",
        ]
        read_only_fields = fields


class QuotationVersionSerializer(serializers.ModelSerializer):
    versionNumber = serializers.IntegerField(source="version_number", read_only=True)
    revisionNotes = serializers.CharField(source="revision_notes", read_only=True)
    taxAmount = serializers.DecimalField(source="tax_amount", max_digits=14, decimal_places=2, read_only=True)
    grandTotal = serializers.DecimalField(source="grand_total", max_digits=14, decimal_places=2, read_only=True)
    isCurrent = serializers.BooleanField(source="is_current", read_only=True)
    isSuperseded = serializers.BooleanField(source="is_superseded", read_only=True)
    isFrozen = serializers.BooleanField(source="is_frozen", read_only=True)
    pdfSecureUrl = serializers.URLField(source="pdf_secure_url", read_only=True)
    lineItems = QuotationLineItemSerializer(many=True, read_only=True, source="line_items")
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = QuotationVersion
        fields = [
            "id",
            "quotation",
            "versionNumber",
            "revisionNotes",
            "discount",
            "subtotal",
            "taxAmount",
            "grandTotal",
            "isCurrent",
            "isSuperseded",
            "isFrozen",
            "pdfSecureUrl",
            "lineItems",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields


class QuotationSerializer(serializers.ModelSerializer):
    project = ProjectSerializer(read_only=True)
    projectId = serializers.IntegerField(source="project_id", read_only=True)
    projectName = serializers.SerializerMethodField()
    clientId = serializers.SerializerMethodField()
    clientName = serializers.SerializerMethodField()
    validUntil = serializers.DateField(source="valid_until", read_only=True)
    amount = serializers.SerializerMethodField()
    taxRate = serializers.DecimalField(source="tax_rate", max_digits=5, decimal_places=2, read_only=True)
    versions = serializers.SerializerMethodField()
    items = serializers.SerializerMethodField()
    currentVersion = serializers.SerializerMethodField()
    isDeleted = serializers.BooleanField(source="is_deleted", read_only=True)
    deletedAt = serializers.DateTimeField(source="deleted_at", read_only=True)
    deletedBy = serializers.PrimaryKeyRelatedField(source="deleted_by", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = Quotation
        fields = [
            "id",
            "project",
            "projectId",
            "projectName",
            "clientId",
            "clientName",
            "title",
            "status",
            "validUntil",
            "amount",
            "taxRate",
            "versions",
            "items",
            "currentVersion",
            "isDeleted",
            "deletedAt",
            "deletedBy",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields

    def get_projectName(self, obj):
        return obj.project.name if obj.project else ""

    def get_clientId(self, obj):
        return obj.project.client_id if (obj.project and obj.project.client_id) else None

    def get_clientName(self, obj):
        if obj.project and obj.project.client:
            return obj.project.client.company or obj.project.client.name
        return ""

    def get_amount(self, obj):
        version = obj.versions.filter(is_current=True).first()
        if version is None:
            version = obj.versions.order_by("-version_number").first()
        if version is None:
            return 0.0
        return float(version.grand_total)

    def get_versions(self, obj):
        versions_list = []
        for v in obj.versions.all().order_by("version_number"):
            versions_list.append({
                "version": v.version_number,
                "amount": float(v.grand_total),
                "changes": v.revision_notes or f"Version {v.version_number}",
                "createdAt": v.created_at.strftime("%Y-%m-%d") if v.created_at else "",
            })
        return versions_list

    def get_items(self, obj):
        version = obj.versions.filter(is_current=True).first()
        if version is None:
            version = obj.versions.order_by("-version_number").first()
        if version is None:
            return []
        items_list = []
        for line in version.line_items.all().order_by("id"):
            items_list.append({
                "id": line.id,
                "description": line.description,
                "quantity": float(line.quantity),
                "unit": line.unit,
                "rate": float(line.rate),
                "amount": float(line.amount),
                "source": line.source,
            })
        return items_list

    def get_currentVersion(self, obj):
        version = obj.versions.filter(is_current=True).first()
        if version is None:
            return None
        return QuotationVersionSerializer(version).data


class QuotationItemInputSerializer(serializers.Serializer):
    description = serializers.CharField(max_length=255)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.00"))

    def validate_description(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Description is required.")
        return value


class QuotationCreateSerializer(serializers.Serializer):
    project_id = serializers.PrimaryKeyRelatedField(
        source="project",
        queryset=Project.objects.all(),
        required=False,
    )
    title = serializers.CharField(max_length=255)
    tax_rate = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        default=Decimal("0.00"),
    )
    discount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        required=False,
        default=Decimal("0.00"),
    )
    valid_until = serializers.DateField(required=False, allow_null=True, default=None)
    items = QuotationItemInputSerializer(many=True, required=False, default=None)

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "projectId" in data and "project_id" not in data:
            data["project_id"] = data["projectId"]
        if "validUntil" in data and "valid_until" not in data:
            data["valid_until"] = data["validUntil"]
        if "taxRate" in data and "tax_rate" not in data:
            data["tax_rate"] = data["taxRate"]
        return super().to_internal_value(data)

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Title is required.")
        return value

    def validate_tax_rate(self, value):
        if value < Decimal("0") or value > Decimal("100"):
            raise serializers.ValidationError("Tax rate must be between 0 and 100.")
        return value

    def validate_discount(self, value):
        if value < Decimal("0"):
            raise serializers.ValidationError("Discount must be zero or greater.")
        return value

    def validate(self, attrs):
        if "project" not in attrs:
            raise serializers.ValidationError({"project_id": ["Project ID is required."]})
        if "boq_item_ids" not in attrs:
            items = attrs.get("items")
            discount = attrs.get("discount", Decimal("0.00"))
            if items is not None:
                subtotal = sum((Decimal(str(item["amount"])) for item in items), Decimal("0.00"))
                if discount > subtotal:
                    raise serializers.ValidationError({"discount": ["Discount cannot exceed the subtotal."]})
            elif discount > Decimal("0.00"):
                raise serializers.ValidationError({"discount": ["Discount cannot exceed the subtotal."]})
        return attrs


class QuotationCreateWithBoqSerializer(QuotationCreateSerializer):
    boq_item_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
    )
    discount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        required=False,
        default=Decimal("0.00"),
    )
    revision_notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        attrs = super().validate(attrs)
        discount = attrs.get("discount", Decimal("0.00"))
        if attrs.get("boq_item_ids"):
            project = attrs.get("project")
            boq_items = BOQItem.objects.filter(
                pk__in=attrs["boq_item_ids"],
                category__is_deleted=False,
                category__floor_area__is_deleted=False,
                category__floor_area__boq__is_deleted=False,
                category__floor_area__boq__project__is_deleted=False,
            )
            if project:
                boq_items = boq_items.filter(category__floor_area__boq__project=project)
            item_amounts_by_id = {item.pk: item.amount for item in boq_items}
            if len(item_amounts_by_id) != len(set(attrs["boq_item_ids"])):
                raise serializers.ValidationError(
                    {"boq_item_ids": ["Selected BOQ item is invalid, deleted, or does not belong to this project."]}
                )
            if discount > Decimal("0.00"):
                subtotal = sum(
                    (item_amounts_by_id[boq_item_id] for boq_item_id in attrs["boq_item_ids"]),
                    Decimal("0.00"),
                )
                if discount > subtotal:
                    raise serializers.ValidationError({"discount": ["Discount cannot exceed the subtotal."]})
        return attrs


STATUS_CHOICES_WITH_ACCEPTED = QuotationStatus.CHOICES + [("accepted", "Accepted")]


class QuotationUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False)
    status = serializers.ChoiceField(choices=STATUS_CHOICES_WITH_ACCEPTED, required=False)
    tax_rate = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
    )
    discount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        required=False,
    )
    valid_until = serializers.DateField(required=False, allow_null=True)

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "validUntil" in data and "valid_until" not in data:
            data["valid_until"] = data["validUntil"]
        if "taxRate" in data and "tax_rate" not in data:
            data["tax_rate"] = data["taxRate"]
        if data.get("status") == "accepted":
            data["status"] = QuotationStatus.APPROVED
        return super().to_internal_value(data)

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Title is required.")
        return value

    def validate_tax_rate(self, value):
        if value < Decimal("0") or value > Decimal("100"):
            raise serializers.ValidationError("Tax rate must be between 0 and 100.")
        return value

    def validate_discount(self, value):
        if value < Decimal("0"):
            raise serializers.ValidationError("Discount must be zero or greater.")
        return value

    def validate(self, attrs):
        quotation = self.context.get("quotation")
        if quotation and "discount" in attrs:
            current_version = quotation.versions.filter(is_current=True).first()
            if current_version:
                if current_version.line_items.exists():
                    if attrs["discount"] > current_version.subtotal:
                        raise serializers.ValidationError({"discount": ["Discount cannot exceed the subtotal."]})
                elif attrs["discount"] > Decimal("0.00"):
                    raise serializers.ValidationError({"discount": ["Discount cannot exceed the subtotal."]})
        return attrs


QuotationStatusUpdateSerializer = QuotationUpdateSerializer


class QuotationVersionCreateSerializer(serializers.Serializer):
    revision_notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    discount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        required=False,
        default=Decimal("0.00"),
    )
    copy_from_current = serializers.BooleanField(required=False, default=False)

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "revisionNotes" in data and "revision_notes" not in data:
            data["revision_notes"] = data["revisionNotes"]
        if "copyFromCurrent" in data and "copy_from_current" not in data:
            data["copy_from_current"] = data["copyFromCurrent"]
        return super().to_internal_value(data)

    def validate_discount(self, value):
        if value < Decimal("0"):
            raise serializers.ValidationError("Discount must be zero or greater.")
        return value

    def validate(self, attrs):
        quotation = self.context.get("quotation")
        discount = attrs.get("discount", Decimal("0.00"))
        if quotation and attrs.get("copy_from_current") and discount > Decimal("0.00"):
            current = quotation.versions.filter(is_current=True).first()
            if current and discount > current.subtotal:
                raise serializers.ValidationError({"discount": ["Discount cannot exceed the subtotal."]})
        return attrs


class QuotationVersionUpdateSerializer(serializers.Serializer):
    revision_notes = serializers.CharField(max_length=255, required=False, allow_blank=True)
    discount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        required=False,
    )
    tax_rate = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
    )

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, "copy") else dict(data)
        if "revisionNotes" in data and "revision_notes" not in data:
            data["revision_notes"] = data["revisionNotes"]
        if "taxRate" in data and "tax_rate" not in data:
            data["tax_rate"] = data["taxRate"]
        return super().to_internal_value(data)

    def validate_discount(self, value):
        if value < Decimal("0"):
            raise serializers.ValidationError("Discount must be zero or greater.")
        return value

    def validate_tax_rate(self, value):
        if value < Decimal("0") or value > Decimal("100"):
            raise serializers.ValidationError("Tax rate must be between 0 and 100.")
        return value

    def validate(self, attrs):
        version = self.context.get("version")
        if version and "discount" in attrs:
            if version.line_items.exists():
                if attrs["discount"] > version.subtotal:
                    raise serializers.ValidationError({"discount": ["Discount cannot exceed the subtotal."]})
            elif attrs["discount"] > Decimal("0.00"):
                raise serializers.ValidationError({"discount": ["Discount cannot exceed the subtotal."]})
        return attrs


QuotationVersionDiscountSerializer = QuotationVersionUpdateSerializer


class BoqLineItemCreateSerializer(serializers.Serializer):
    boq_item_id = serializers.IntegerField(min_value=1)


class ManualLineItemCreateSerializer(serializers.Serializer):
    description = serializers.CharField(max_length=255)
    quantity = serializers.DecimalField(max_digits=12, decimal_places=2)
    unit = serializers.CharField(max_length=32)
    rate = serializers.DecimalField(max_digits=12, decimal_places=2)

    def validate_description(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Description is required.")
        return value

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
        if value < Decimal("0"):
            raise serializers.ValidationError("Rate must be zero or greater.")
        return value

    def validate(self, attrs):
        if "amount" in self.initial_data:
            raise serializers.ValidationError({"amount": ["Client-provided amount is not allowed."]})
        return attrs


class LineItemUpdateSerializer(serializers.Serializer):
    description = serializers.CharField(max_length=255, required=False)
    quantity = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, min_value=Decimal("0.01"))
    unit = serializers.CharField(max_length=32, required=False)
    rate = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, min_value=Decimal("0.00"))

    def validate_description(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Description is required.")
        return value

    def validate_unit(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Unit is required.")
        return value

    def validate(self, attrs):
        if "amount" in self.initial_data:
            raise serializers.ValidationError({"amount": ["Client-provided amount is not allowed."]})
        return attrs

