from rest_framework import serializers

from apps.clients.constants import CommunicationType
from apps.clients.models import Client, ClientCommunication


class ClientSerializer(serializers.ModelSerializer):
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)
    isDeleted = serializers.BooleanField(source="is_deleted", read_only=True)
    deletedAt = serializers.DateTimeField(source="deleted_at", read_only=True, allow_null=True)
    deletedBy = serializers.SerializerMethodField()
    projectCount = serializers.SerializerMethodField()
    activeProjects = serializers.SerializerMethodField()
    totalRevenue = serializers.SerializerMethodField()
    lastContact = serializers.SerializerMethodField()
    hasAccount = serializers.SerializerMethodField()
    userId = serializers.SerializerMethodField()
    userEmail = serializers.SerializerMethodField()
    isAccountActive = serializers.SerializerMethodField()

    class Meta:
        model = Client
        fields = [
            "id",
            "name",
            "email",
            "phone",
            "company",
            "gstin",
            "city",
            "type",
            "notes",
            "projectCount",
            "activeProjects",
            "totalRevenue",
            "lastContact",
            "hasAccount",
            "userId",
            "userEmail",
            "isAccountActive",
            "createdAt",
            "updatedAt",
            "isDeleted",
            "deletedAt",
            "deletedBy",
        ]
        read_only_fields = [
            "id",
            "projectCount",
            "activeProjects",
            "totalRevenue",
            "lastContact",
            "hasAccount",
            "userId",
            "userEmail",
            "isAccountActive",
            "createdAt",
            "updatedAt",
            "isDeleted",
            "deletedAt",
            "deletedBy",
        ]

    def get_deletedBy(self, obj):
        if not obj.deleted_by:
            return ""
        full_name = obj.deleted_by.get_full_name() if hasattr(obj.deleted_by, "get_full_name") else ""
        return full_name.strip() if full_name and full_name.strip() else (obj.deleted_by.email or "")


    def _get_project_counts(self, obj):
        if not hasattr(obj, "_cached_project_counts"):
            try:
                from django.apps import apps as django_apps
                Project = django_apps.get_model("projects", "Project")
                from apps.projects.constants import ACTIVE_PROJECT_STATUSES

                projects = Project.objects.filter(client_id=obj.pk)
                total = projects.count()
                active = projects.filter(status__in=ACTIVE_PROJECT_STATUSES).count()
                obj._cached_project_counts = (total, active)
            except (LookupError, Exception):
                obj._cached_project_counts = (0, 0)
        return obj._cached_project_counts

    def get_projectCount(self, obj):
        return self._get_project_counts(obj)[0]

    def get_activeProjects(self, obj):
        return self._get_project_counts(obj)[1]

    def get_totalRevenue(self, obj):
        if not hasattr(obj, "_cached_total_revenue"):
            from decimal import Decimal
            revenue = Decimal("0.00")
            try:
                from django.apps import apps as django_apps
                Invoice = django_apps.get_model("projects", "Invoice")
                from django.db.models import Sum
                from apps.projects.constants import InvoiceStatus

                paid_total = Invoice.objects.filter(
                    project__client_id=obj.pk,
                    status=InvoiceStatus.PAID,
                ).aggregate(total=Sum("amount"))["total"]

                if paid_total is not None:
                    revenue = paid_total
                else:
                    Payment = django_apps.get_model("projects", "Payment")
                    pay_total = Payment.objects.filter(
                        project__client_id=obj.pk,
                    ).aggregate(total=Sum("amount"))["total"]
                    if pay_total is not None:
                        revenue = pay_total
            except (LookupError, Exception):
                pass
            val = float(revenue)
            obj._cached_total_revenue = int(val) if val.is_integer() else val
        return obj._cached_total_revenue

    def get_lastContact(self, obj):
        if not hasattr(obj, "_cached_last_contact"):
            dates = []
            if obj.updated_at:
                dates.append(obj.updated_at)
            elif obj.created_at:
                dates.append(obj.created_at)

            try:
                from django.apps import apps as django_apps
                Project = django_apps.get_model("projects", "Project")
                latest_proj = (
                    Project.objects.filter(client_id=obj.pk)
                    .order_by("-updated_at")
                    .first()
                )
                if latest_proj and latest_proj.updated_at:
                    dates.append(latest_proj.updated_at)
            except (LookupError, Exception):
                pass

            if dates:
                latest_dt = max(dates)
                obj._cached_last_contact = latest_dt.strftime("%Y-%m-%d")
            else:
                obj._cached_last_contact = None
        return obj._cached_last_contact

    def _get_client_user(self, obj):
        if not hasattr(obj, "_cached_client_user"):
            from apps.accounts.models import UserRole

            client_user = None
            if hasattr(obj, "_prefetched_objects_cache") and "users" in obj._prefetched_objects_cache:
                for u in obj.users.all():
                    if u.role == UserRole.CLIENT:
                        client_user = u
                        break
            else:
                client_user = obj.users.filter(role=UserRole.CLIENT).first()
            obj._cached_client_user = client_user
        return obj._cached_client_user

    def get_hasAccount(self, obj):
        return self._get_client_user(obj) is not None

    def get_userId(self, obj):
        user = self._get_client_user(obj)
        return user.id if user else None

    def get_userEmail(self, obj):
        user = self._get_client_user(obj)
        return user.email if user else None

    def get_isAccountActive(self, obj):
        user = self._get_client_user(obj)
        return user.is_active if user else False


class ClientCreateSerializer(serializers.ModelSerializer):
    account = serializers.DictField(required=False, write_only=True)
    password = serializers.CharField(required=False, write_only=True, allow_blank=True, trim_whitespace=False)
    accountEmail = serializers.EmailField(required=False, write_only=True)
    createAccount = serializers.BooleanField(required=False, write_only=True, default=False)

    class Meta:
        model = Client
        fields = [
            "name",
            "email",
            "phone",
            "company",
            "gstin",
            "city",
            "type",
            "notes",
            "account",
            "password",
            "accountEmail",
            "createAccount",
        ]

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        return value

    def validate(self, attrs):
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError as DjangoValidationError
        from apps.accounts.models import User

        account = attrs.pop("account", None)
        password = attrs.pop("password", None)
        create_account = attrs.pop("createAccount", False)
        account_email = attrs.pop("accountEmail", None)

        has_account_request = bool(account or password or create_account or account_email)

        if has_account_request:
            email = None
            if isinstance(account, dict) and account.get("email"):
                email = str(account.get("email")).strip().lower()
            elif account_email:
                email = str(account_email).strip().lower()
            elif attrs.get("email"):
                email = str(attrs.get("email")).strip().lower()

            if not email:
                raise serializers.ValidationError({
                    "account": {"email": ["Email address is required to create a login account."]}
                })

            if User.objects.filter(email__iexact=email).exists():
                raise serializers.ValidationError({
                    "account": {"email": ["A user with this email address already exists."]}
                })

            pwd = None
            if isinstance(account, dict) and account.get("password"):
                pwd = account.get("password")
            elif password:
                pwd = password

            if not pwd:
                raise serializers.ValidationError({
                    "account": {"password": ["Password is required to create a login account."]}
                })

            try:
                validate_password(pwd)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({
                    "account": {"password": list(exc.messages)}
                })

            first_name = ""
            last_name = ""
            if isinstance(account, dict):
                first_name = (account.get("firstName") or account.get("first_name") or "").strip()
                last_name = (account.get("lastName") or account.get("last_name") or "").strip()

            if not first_name and not last_name:
                name_parts = (attrs.get("name") or "").strip().split(" ", 1)
                first_name = name_parts[0]
                last_name = name_parts[1] if len(name_parts) > 1 else ""

            attrs["_account_data"] = {
                "email": email,
                "password": pwd,
                "first_name": first_name,
                "last_name": last_name,
            }

        return attrs


class ClientAccountCreateSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    password = serializers.CharField(write_only=True, required=True, trim_whitespace=False)
    firstName = serializers.CharField(required=False, allow_blank=True, default="")
    lastName = serializers.CharField(required=False, allow_blank=True, default="")
    first_name = serializers.CharField(required=False, allow_blank=True, default="")
    last_name = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError as DjangoValidationError
        from apps.accounts.models import User, UserRole

        client = self.context.get("client")
        if client is None:
            raise serializers.ValidationError({"client": ["Client context is required."]})

        if User.objects.filter(client=client, role=UserRole.CLIENT).exists():
            raise serializers.ValidationError({
                "client": ["A login account already exists for this client."]
            })

        email = attrs.get("email") or client.email
        if not email or not str(email).strip():
            raise serializers.ValidationError({
                "email": ["Email address is required."]
            })
        normalized_email = str(email).strip().lower()

        if User.objects.filter(email__iexact=normalized_email).exists():
            raise serializers.ValidationError({
                "email": ["A user with this email address already exists."]
            })

        attrs["email"] = normalized_email

        try:
            validate_password(attrs["password"])
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})

        first_name = (attrs.get("first_name") or attrs.get("firstName") or "").strip()
        last_name = (attrs.get("last_name") or attrs.get("lastName") or "").strip()

        if not first_name and not last_name:
            name_parts = (client.name or "").strip().split(" ", 1)
            first_name = name_parts[0]
            last_name = name_parts[1] if len(name_parts) > 1 else ""

        attrs["first_name"] = first_name
        attrs["last_name"] = last_name
        attrs.pop("firstName", None)
        attrs.pop("lastName", None)

        return attrs


class ClientUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = [
            "name",
            "email",
            "phone",
            "company",
            "gstin",
            "city",
            "type",
            "notes",
        ]
        extra_kwargs = {
            "name": {"required": False},
            "email": {"required": False},
            "phone": {"required": False},
            "company": {"required": False},
            "gstin": {"required": False},
            "city": {"required": False},
            "type": {"required": False},
            "notes": {"required": False},
        }

    def validate_name(self, value):
        if value is not None:
            value = value.strip()
            if not value:
                raise serializers.ValidationError("Name cannot be blank.")
        return value


class ClientCommunicationSerializer(serializers.ModelSerializer):
    """
    Serializer for CRM client communication history matching frontend requirements:
    id, clientId, type, subject, summary, date, createdAt, author.
    """

    clientId = serializers.IntegerField(source="client_id", read_only=True)
    date = serializers.DateField(source="communication_date")
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    author = serializers.SerializerMethodField()

    class Meta:
        model = ClientCommunication
        fields = [
            "id",
            "clientId",
            "type",
            "subject",
            "summary",
            "date",
            "createdAt",
            "author",
        ]
        read_only_fields = [
            "id",
            "clientId",
            "createdAt",
            "author",
        ]

    def get_author(self, obj):
        author = obj.author
        if not author:
            return None
        full_name = author.get_full_name() if hasattr(author, "get_full_name") else ""
        name = full_name.strip() or author.email
        return {
            "id": author.pk,
            "name": name,
            "email": author.email,
            "role": getattr(author, "role", "admin"),
        }


class CaseInsensitiveChoiceField(serializers.ChoiceField):
    def to_internal_value(self, data):
        if isinstance(data, str):
            data = data.lower().strip()
        return super().to_internal_value(data)


class ClientCommunicationWriteSerializer(serializers.Serializer):
    """
    Serializer for validating incoming CRM client communication payloads.
    Never trusts author or client from body; resolved from user and URL.
    """

    type = CaseInsensitiveChoiceField(
        choices=CommunicationType.CHOICES,
        error_messages={
            "required": "Communication type is required.",
            "invalid_choice": f"Invalid communication type. Must be one of: {', '.join([c[0] for c in CommunicationType.CHOICES])}.",
        },
    )
    subject = serializers.CharField(
        max_length=255,
        error_messages={"required": "Subject is required."},
    )
    summary = serializers.CharField(
        error_messages={"required": "Summary is required."},
    )
    date = serializers.DateField(
        required=False,
        input_formats=["%Y-%m-%d", "iso-8601"],
        error_messages={"invalid": "Invalid date format. Expected YYYY-MM-DD."},
    )
    communication_date = serializers.DateField(
        required=False,
        input_formats=["%Y-%m-%d", "iso-8601"],
        error_messages={"invalid": "Invalid date format. Expected YYYY-MM-DD."},
    )

    def validate_type(self, value):
        if isinstance(value, str):
            value = value.lower().strip()
        valid_choices = [c[0] for c in CommunicationType.CHOICES]
        if value not in valid_choices:
            raise serializers.ValidationError(
                f"Invalid communication type. Must be one of: {', '.join(valid_choices)}."
            )
        return value

    def validate_subject(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("Subject is required.")
        return value.strip()

    def validate_summary(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("Summary is required.")
        return value.strip()

    def validate(self, attrs):
        comm_date = attrs.get("date") or attrs.get("communication_date")
        if not comm_date:
            raise serializers.ValidationError({"date": ["Date is required."]})
        attrs["communication_date"] = comm_date
        return attrs

