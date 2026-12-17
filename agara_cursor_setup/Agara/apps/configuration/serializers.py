from rest_framework import serializers

from apps.configuration.models import CompanySettings


class CompanySettingsSerializer(serializers.ModelSerializer):
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = CompanySettings
        fields = ["id", "name", "email", "phone", "createdAt", "updatedAt"]
        read_only_fields = fields


class ClientCompanySettingsSerializer(serializers.ModelSerializer):
    """
    Client-safe company settings serializer.
    Exposes only approved non-sensitive studio contact fields.
    """
    class Meta:
        model = CompanySettings
        fields = ["name", "email", "phone"]
        read_only_fields = fields


class CompanySettingsUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanySettings
        fields = ["name", "email", "phone"]
        extra_kwargs = {
            "name": {"required": False},
            "email": {"required": False, "allow_blank": True},
            "phone": {"required": False, "allow_blank": True},
        }

    def to_internal_value(self, data):
        if isinstance(data, dict):
            unknown_fields = set(data.keys()) - set(self.fields.keys())
            if unknown_fields:
                raise serializers.ValidationError(
                    {
                        field: ["This field is not allowed."]
                        for field in sorted(unknown_fields)
                    }
                )
        return super().to_internal_value(data)

    def validate_name(self, value):
        if value is not None:
            value = value.strip()
            if not value:
                raise serializers.ValidationError("Name cannot be blank.")
        return value

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError(
                {"non_field_errors": ["At least one field is required."]}
            )
        return attrs
