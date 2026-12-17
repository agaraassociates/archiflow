from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.accounts.models import User, UserRole
from apps.clients.models import Client
from apps.core.permissions import CANONICAL_PERMISSIONS


class UserClientSerializer(serializers.ModelSerializer):
    companyName = serializers.CharField(source="company", read_only=True)

    class Meta:
        model = Client
        fields = ["id", "name", "companyName", "email", "phone", "city"]
        read_only_fields = fields


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class UserSerializer(serializers.ModelSerializer):
    firstName = serializers.CharField(source="first_name", read_only=True)
    lastName = serializers.CharField(source="last_name", read_only=True)
    isStaff = serializers.BooleanField(source="is_staff", read_only=True)
    isSuperuser = serializers.BooleanField(source="is_superuser", read_only=True)
    isActive = serializers.BooleanField(source="is_active", read_only=True)
    dateJoined = serializers.DateTimeField(source="date_joined", read_only=True)
    lastLogin = serializers.DateTimeField(source="last_login", read_only=True)
    role = serializers.CharField(read_only=True)
    founderSlot = serializers.IntegerField(source="founder_slot", read_only=True, allow_null=True)
    restrictions = serializers.JSONField(read_only=True)
    client = UserClientSerializer(read_only=True, allow_null=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "firstName",
            "lastName",
            "isStaff",
            "isSuperuser",
            "isActive",
            "dateJoined",
            "lastLogin",
            "role",
            "founderSlot",
            "restrictions",
            "client",
        ]
        read_only_fields = fields

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        # Provide snake_case aliases for API clients
        ret["first_name"] = ret["firstName"]
        ret["last_name"] = ret["lastName"]
        ret["is_staff"] = ret["isStaff"]
        ret["is_superuser"] = ret["isSuperuser"]
        ret["is_active"] = ret["isActive"]
        ret["date_joined"] = ret["dateJoined"]
        ret["last_login"] = ret["lastLogin"]
        ret["founder_slot"] = ret["founderSlot"]
        return ret


class UserCreateSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, required=True, trim_whitespace=False)
    role = serializers.ChoiceField(choices=UserRole.choices, default=UserRole.ADMIN, required=False)
    firstName = serializers.CharField(required=False, allow_blank=True, default="")
    lastName = serializers.CharField(required=False, allow_blank=True, default="")
    first_name = serializers.CharField(required=False, allow_blank=True, default="")
    last_name = serializers.CharField(required=False, allow_blank=True, default="")
    client = serializers.PrimaryKeyRelatedField(
        queryset=Client.objects.all(),
        required=False,
        allow_null=True,
        default=None,
    )
    clientId = serializers.PrimaryKeyRelatedField(
        queryset=Client.objects.all(),
        required=False,
        allow_null=True,
        default=None,
    )
    client_id = serializers.PrimaryKeyRelatedField(
        queryset=Client.objects.all(),
        required=False,
        allow_null=True,
        default=None,
    )
    restrictions = serializers.JSONField(required=False, default=dict)

    def validate_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages))
        return value

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email address already exists.")
        return normalized

    def validate_restrictions(self, value):
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("Restrictions must be a JSON object (dictionary).")
        from apps.core.permissions import CANONICAL_PERMISSIONS

        for key, val in value.items():
            if type(val) is not bool:
                raise serializers.ValidationError(
                    f"Restriction value for '{key}' must be a boolean (true or false)."
                )
            if key not in CANONICAL_PERMISSIONS:
                raise serializers.ValidationError(
                    f"Invalid permission key '{key}'. Must be one of the 56 canonical permissions."
                )
        return value

    def validate(self, attrs):
        # Resolve firstName / first_name
        first_name = attrs.get("first_name") or attrs.get("firstName") or ""
        attrs["first_name"] = first_name
        attrs.pop("firstName", None)

        # Resolve lastName / last_name
        last_name = attrs.get("last_name") or attrs.get("lastName") or ""
        attrs["last_name"] = last_name
        attrs.pop("lastName", None)

        # Resolve client / clientId / client_id
        client = attrs.get("client") or attrs.get("clientId") or attrs.get("client_id")
        attrs["client"] = client
        attrs.pop("clientId", None)
        attrs.pop("client_id", None)

        role = attrs.get("role", UserRole.ADMIN)

        request = self.context.get("request")
        actor = getattr(request, "user", None)

        # Disallow founder creation
        if role == UserRole.FOUNDER:
            raise serializers.ValidationError({"role": "Founder accounts cannot be created via the API."})

        # Disallow Co-Founder creation (deprecated role — only 2 equal Founders allowed)
        if role == UserRole.CO_FOUNDER:
            raise serializers.ValidationError({"role": "The Co-Founder role is deprecated and cannot be created."})

        # Client role must have client and prevent duplicate client accounts
        if role == UserRole.CLIENT:
            if not client:
                raise serializers.ValidationError({"client": "Client accounts must be associated with a valid Client record."})
            if User.objects.filter(client=client, role=UserRole.CLIENT).exists():
                raise serializers.ValidationError({"client": "A user account already exists for this client."})

        # Staff roles must NOT have client
        if role != UserRole.CLIENT and client:
            raise serializers.ValidationError({"client": "Internal staff accounts cannot be associated with a Client record."})

        # Actor permission checks: Only active Founders may create Admin or Client accounts
        if actor and getattr(actor, "is_authenticated", False):
            if actor.role != UserRole.FOUNDER:
                raise serializers.ValidationError({"role": "Only Founder accounts can create user accounts."})
            if attrs.get("restrictions") and actor.role != UserRole.FOUNDER:
                raise serializers.ValidationError({"restrictions": "Only Founders can configure user restrictions."})

        return attrs


class UserUpdateSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    role = serializers.ChoiceField(choices=UserRole.choices, required=False)
    firstName = serializers.CharField(required=False, allow_blank=True)
    lastName = serializers.CharField(required=False, allow_blank=True)
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)
    client = serializers.PrimaryKeyRelatedField(
        queryset=Client.objects.all(),
        required=False,
        allow_null=True,
    )
    clientId = serializers.PrimaryKeyRelatedField(
        queryset=Client.objects.all(),
        required=False,
        allow_null=True,
    )
    client_id = serializers.PrimaryKeyRelatedField(
        queryset=Client.objects.all(),
        required=False,
        allow_null=True,
    )
    restrictions = serializers.JSONField(required=False)
    isActive = serializers.BooleanField(required=False)
    is_active = serializers.BooleanField(required=False)
    password = serializers.CharField(write_only=True, required=False, trim_whitespace=False)

    def validate_password(self, value):
        if value:
            try:
                validate_password(value)
            except DjangoValidationError as exc:
                raise serializers.ValidationError(list(exc.messages))
        return value

    def validate_restrictions(self, value):
        if value is not None and not isinstance(value, dict):
            raise serializers.ValidationError("Restrictions must be a JSON object (dictionary).")
        if value is not None:
            from apps.core.permissions import CANONICAL_PERMISSIONS

            for key, val in value.items():
                if type(val) is not bool:
                    raise serializers.ValidationError(
                        f"Restriction value for '{key}' must be a boolean (true or false)."
                    )
                if key not in CANONICAL_PERMISSIONS:
                    raise serializers.ValidationError(
                        f"Invalid permission key '{key}'. Must be one of the 56 canonical permissions."
                    )
        return value

    def validate(self, attrs):
        instance = self.instance
        request = self.context.get("request")
        actor = getattr(request, "user", None)

        # Resolve first_name
        if "firstName" in attrs and "first_name" not in attrs:
            attrs["first_name"] = attrs.pop("firstName")
        elif "firstName" in attrs:
            attrs.pop("firstName")

        # Resolve last_name
        if "lastName" in attrs and "last_name" not in attrs:
            attrs["last_name"] = attrs.pop("lastName")
        elif "lastName" in attrs:
            attrs.pop("lastName")

        # Resolve client
        if "clientId" in attrs and "client" not in attrs:
            attrs["client"] = attrs.pop("clientId")
        elif "clientId" in attrs:
            attrs.pop("clientId")
        if "client_id" in attrs and "client" not in attrs:
            attrs["client"] = attrs.pop("client_id")
        elif "client_id" in attrs:
            attrs.pop("client_id")

        # Resolve is_active
        if "isActive" in attrs and "is_active" not in attrs:
            attrs["is_active"] = attrs.pop("isActive")
        elif "isActive" in attrs:
            attrs.pop("isActive")

        # Email uniqueness if changed
        if "email" in attrs:
            new_email = attrs["email"].strip().lower()
            attrs["email"] = new_email
            if instance and new_email != instance.email.lower():
                if User.objects.filter(email__iexact=new_email).exclude(pk=instance.pk).exists():
                    raise serializers.ValidationError({"email": "A user with this email address already exists."})

        # Role checks and Actor authorization
        if instance:
            from apps.accounts.services import _log_founder_protection_blocked

            # Reject immutable system/slot fields if submitted in payload
            raw_data = getattr(self, "initial_data", None) or {}
            forbidden_fields = [k for k in ("founder_slot", "founderSlot", "is_staff", "isStaff", "is_superuser", "isSuperuser") if k in raw_data]
            if forbidden_fields:
                if instance.role == UserRole.FOUNDER:
                    _log_founder_protection_blocked(actor, instance, f"Attempted to modify immutable Founder fields: {forbidden_fields}", request)
                raise serializers.ValidationError({"detail": f"Fields {', '.join(forbidden_fields)} cannot be modified."})

            # Founder mutual protection rules
            if instance.role == UserRole.FOUNDER:
                if actor and actor.pk != instance.pk:
                    _log_founder_protection_blocked(actor, instance, "Neither Founder can modify, deactivate, demote, restrict, or delete the other Founder.", request)
                    raise serializers.ValidationError(
                        {"detail": "Neither Founder can modify, deactivate, demote, restrict, or delete the other Founder."}
                    )
                # Founder self-update restrictions: name and password only
                if "role" in attrs and attrs["role"] != UserRole.FOUNDER:
                    _log_founder_protection_blocked(actor, instance, "The Founder account role cannot be changed.", request)
                    raise serializers.ValidationError({"role": "The Founder account role cannot be changed."})
                if "restrictions" in attrs:
                    _log_founder_protection_blocked(actor, instance, "Founders cannot have restrictions configured.", request)
                    raise serializers.ValidationError({"restrictions": "Founders cannot have restrictions configured."})
                if "is_active" in attrs and not attrs["is_active"]:
                    _log_founder_protection_blocked(actor, instance, "Founders cannot deactivate their own account.", request)
                    raise serializers.ValidationError({"is_active": "Founders cannot deactivate their own account."})
                if "email" in attrs and attrs["email"] != instance.email.lower():
                    _log_founder_protection_blocked(actor, instance, "Founder email address cannot be changed via profile update.", request)
                    raise serializers.ValidationError({"email": "Founder email address cannot be changed via profile update."})

            # Non-founder cannot be promoted to Founder
            if attrs.get("role") == UserRole.FOUNDER and instance.role != UserRole.FOUNDER:
                _log_founder_protection_blocked(actor, instance, "Users cannot be promoted to Founder.", request)
                raise serializers.ValidationError({"role": "Users cannot be promoted to Founder."})

            # Disallow Co-Founder role assignment (deprecated tier)
            if "role" in attrs and attrs["role"] == UserRole.CO_FOUNDER and instance.role != UserRole.CO_FOUNDER:
                raise serializers.ValidationError({"role": "The Co-Founder role is deprecated and cannot be assigned."})

            # Non-Founder actor boundary
            if actor and getattr(actor, "is_authenticated", False):
                if actor.role != UserRole.FOUNDER:
                    if instance.pk != actor.pk:
                        raise serializers.ValidationError({"detail": "Only Founder accounts can modify other user accounts."})
                    # Non-Founder self-update: allow only first_name, last_name, password
                    if "restrictions" in attrs:
                        raise serializers.ValidationError({"restrictions": "Administrators cannot modify their own permissions."})
                    if "role" in attrs:
                        raise serializers.ValidationError({"role": "Administrators cannot modify their own role."})
                    if "is_active" in attrs:
                        raise serializers.ValidationError({"is_active": "Administrators cannot deactivate their own account."})
                    if "email" in attrs and attrs["email"] != instance.email.lower():
                        raise serializers.ValidationError({"email": "Administrators cannot change their own email address."})
                    if "client" in attrs:
                        raise serializers.ValidationError({"client": "You cannot modify your client association."})

                # Only Founder can edit restrictions
                if "restrictions" in attrs and actor.role != UserRole.FOUNDER:
                    raise serializers.ValidationError({"restrictions": "Only Founders can configure user restrictions."})

            # Target role after update
            effective_role = attrs.get("role", instance.role)
            effective_client = attrs["client"] if "client" in attrs else instance.client

            if effective_role == UserRole.CLIENT:
                if not effective_client:
                    raise serializers.ValidationError({"client": "Client accounts must be associated with a valid Client record."})
                if User.objects.filter(client=effective_client, role=UserRole.CLIENT).exclude(pk=instance.pk).exists():
                    raise serializers.ValidationError({"client": "A user account already exists for this client."})
            if effective_role != UserRole.CLIENT and effective_client:
                raise serializers.ValidationError({"client": "Internal staff accounts cannot be associated with a Client record."})

        return attrs


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField(required=True)
    token = serializers.CharField(required=True)
    new_password = serializers.CharField(write_only=True, required=True, trim_whitespace=False)

    def validate_new_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages))
        return value
