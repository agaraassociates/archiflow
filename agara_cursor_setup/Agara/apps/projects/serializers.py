import json

from rest_framework import serializers

from apps.accounts.models import UserRole
from apps.audit.models import AuditLog
from apps.calendar.constants import MilestoneStatus
from apps.calendar.models import CalendarEvent
from apps.clients.models import Client
from apps.clients.serializers import ClientSerializer
from apps.projects.constants import (
    CommentVisibility,
    InvoiceStatus,
    IssuePriority,
    IssueStatus,
    ProjectStatus,
    QueryStatus,
    TaskColumn,
    TaskPriority,
)
from apps.projects.models import (
    ClientQuery,
    ClientQueryComment,
    Expense,
    Invoice,
    Payment,
    Project,
    ProjectTask,
    SiteIssue,
    DailyLog,
)

MAX_CONSTRUCTION_METADATA_BYTES = 65536


class ProjectSerializer(serializers.ModelSerializer):
    clientId = serializers.IntegerField(source="client.id", read_only=True, default=None)
    clientName = serializers.CharField(source="client.name", read_only=True, default="")
    progress = serializers.IntegerField(source="progress_percent", read_only=True, allow_null=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    isDeleted = serializers.BooleanField(source="is_deleted", read_only=True)
    deletedAt = serializers.DateTimeField(source="deleted_at", read_only=True, allow_null=True)
    deletedBy = serializers.SerializerMethodField()

    constructionDetails = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()
    city = serializers.SerializerMethodField()
    serviceTypes = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    startDate = serializers.SerializerMethodField()
    expectedCompletion = serializers.SerializerMethodField()
    expectedDate = serializers.SerializerMethodField()
    team = serializers.SerializerMethodField()
    budget = serializers.SerializerMethodField()
    expectedTotalBudget = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            "id",
            "name",
            "clientId",
            "clientName",
            "status",
            "type",
            "progress",
            "budget",
            "expectedTotalBudget",
            "location",
            "city",
            "serviceTypes",
            "description",
            "startDate",
            "expectedCompletion",
            "expectedDate",
            "team",
            "constructionDetails",
            "createdAt",
            "isDeleted",
            "deletedAt",
            "deletedBy",
        ]
        read_only_fields = fields

    def get_deletedBy(self, obj):
        if not obj.deleted_by:
            return ""
        full_name = obj.deleted_by.get_full_name() if hasattr(obj.deleted_by, "get_full_name") else ""
        return full_name.strip() if full_name and full_name.strip() else (obj.deleted_by.email or "")

    def get_constructionDetails(self, obj):
        meta = obj.construction_metadata
        if not isinstance(meta, dict):
            return None

        cd = meta.get("constructionDetails")
        while isinstance(cd, dict) and "constructionDetails" in cd and isinstance(cd["constructionDetails"], dict):
            cd = cd["constructionDetails"]

        if not isinstance(cd, dict):
            construction_keys = {
                "builtUpArea",
                "plotArea",
                "numberOfFloors",
                "constructionType",
                "structuralSystem",
                "foundationType",
                "constructionMethod",
                "contractor",
                "siteMobilizationDate",
                "estimatedConstructionBudget",
                "materialBudget",
                "labourBudget",
                "requiredMachinery",
                "requiredApprovals",
                "safetyCompliance",
                "milestones",
            }
            if any(k in meta for k in construction_keys):
                cd = {k: v for k, v in meta.items() if k in construction_keys}
            else:
                return None

        mock_keys = {
            "seed_mock_id",
            "kanban_tasks",
            "site_photos",
            "daily_logs",
            "issues",
            "risks",
            "constructionDetails",
        }
        cleaned = {k: v for k, v in cd.items() if k not in mock_keys}
        return cleaned if cleaned else None

    def get_location(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict) and meta.get("location"):
            return meta["location"]
        return ""

    def get_city(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict) and meta.get("city"):
            return meta["city"]
        if obj.client and obj.client.city:
            return obj.client.city
        return ""

    def get_serviceTypes(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict) and isinstance(meta.get("serviceTypes"), list):
            return meta["serviceTypes"]
        return []

    def get_description(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict) and meta.get("description"):
            return meta["description"]
        return ""

    def get_startDate(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict) and meta.get("startDate"):
            return meta["startDate"]
        if obj.created_at:
            return str(obj.created_at.date())
        return None

    def get_expectedCompletion(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict):
            if meta.get("expectedCompletion"):
                return str(meta["expectedCompletion"])
            if meta.get("expectedDate"):
                return str(meta["expectedDate"])
            if meta.get("expected_date"):
                return str(meta["expected_date"])
        return None

    def get_expectedDate(self, obj):
        return self.get_expectedCompletion(obj)

    def get_team(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict) and isinstance(meta.get("team"), list):
            return meta["team"]
        return []

    def get_budget(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict):
            if meta.get("budget") is not None:
                return meta["budget"]
            if meta.get("expectedTotalBudget") is not None:
                return meta["expectedTotalBudget"]
            if meta.get("expected_total_budget") is not None:
                return meta["expected_total_budget"]
        return 0

    def get_expectedTotalBudget(self, obj):
        return self.get_budget(obj)

class ClientProjectSerializer(serializers.ModelSerializer):
    """
    Client-safe project serializer.
    Excludes contractor details, construction budgets (material, labour, etc.),
    internal team assignments, and deletion audit metadata.
    """
    clientId = serializers.IntegerField(source="client.id", read_only=True, default=None)
    clientName = serializers.CharField(source="client.name", read_only=True, default="")
    progress = serializers.IntegerField(source="progress_percent", read_only=True, allow_null=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    location = serializers.SerializerMethodField()
    city = serializers.SerializerMethodField()
    serviceTypes = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    startDate = serializers.SerializerMethodField()
    expectedCompletion = serializers.SerializerMethodField()
    expectedDate = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            "id",
            "name",
            "clientId",
            "clientName",
            "status",
            "type",
            "progress",
            "location",
            "city",
            "serviceTypes",
            "description",
            "startDate",
            "expectedCompletion",
            "expectedDate",
            "createdAt",
        ]
        read_only_fields = fields

    def get_location(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict) and meta.get("location"):
            return meta["location"]
        return ""

    def get_city(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict) and meta.get("city"):
            return meta["city"]
        if obj.client and obj.client.city:
            return obj.client.city
        return ""

    def get_serviceTypes(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict) and isinstance(meta.get("serviceTypes"), list):
            return meta["serviceTypes"]
        return []

    def get_description(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict) and meta.get("description"):
            return meta["description"]
        return ""

    def get_startDate(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict) and meta.get("startDate"):
            return meta["startDate"]
        if obj.created_at:
            return str(obj.created_at.date())
        return None

    def get_expectedCompletion(self, obj):
        meta = obj.construction_metadata
        if isinstance(meta, dict):
            if meta.get("expectedCompletion"):
                return str(meta["expectedCompletion"])
            if meta.get("expectedDate"):
                return str(meta["expectedDate"])
            if meta.get("expected_date"):
                return str(meta["expected_date"])
        return None

    def get_expectedDate(self, obj):
        return self.get_expectedCompletion(obj)



def validate_expected_date(date_val):
    if date_val is None or date_val == "":
        return None
    import datetime
    if isinstance(date_val, (datetime.date, datetime.datetime)):
        return date_val.strftime("%Y-%m-%d")
    date_str = str(date_val).strip()
    if not date_str:
        return None
    try:
        parsed = datetime.date.fromisoformat(date_str)
        return parsed.strftime("%Y-%m-%d")
    except (ValueError, TypeError):
        try:
            parsed = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
            return parsed.strftime("%Y-%m-%d")
        except (ValueError, TypeError):
            raise serializers.ValidationError({
                "expectedDate": ["Expected date must be a valid date in YYYY-MM-DD format."],
                "expectedCompletion": ["Expected date must be a valid date in YYYY-MM-DD format."],
            })


def validate_expected_total_budget(budget_val):
    if budget_val is None or budget_val == "":
        return None
    from decimal import Decimal, InvalidOperation
    try:
        val = Decimal(str(budget_val))
    except (InvalidOperation, ValueError, TypeError):
        raise serializers.ValidationError({
            "expectedTotalBudget": ["Expected total budget must be a valid number."],
            "budget": ["Expected total budget must be a valid number."],
        })
    if val < Decimal("0"):
        raise serializers.ValidationError({
            "expectedTotalBudget": ["Expected total budget cannot be negative."],
            "budget": ["Expected total budget cannot be negative."],
        })
    if val == val.to_integral():
        return int(val)
    return float(val)


class ProjectCreateSerializer(serializers.ModelSerializer):
    client_id = serializers.PrimaryKeyRelatedField(
        source="client",
        queryset=Client.objects.all(),
        required=False,
    )
    account = serializers.DictField(required=False, write_only=True)
    password = serializers.CharField(required=False, write_only=True, allow_blank=True, trim_whitespace=False)
    accountEmail = serializers.EmailField(required=False, write_only=True)
    createAccount = serializers.BooleanField(required=False, write_only=True, default=False)
    new_client_name = serializers.CharField(required=False, write_only=True, allow_blank=True)
    new_client_city = serializers.CharField(required=False, write_only=True, allow_blank=True)

    class Meta:
        model = Project
        fields = [
            "client_id",
            "name",
            "type",
            "status",
            "progress_percent",
            "construction_metadata",
            "account",
            "password",
            "accountEmail",
            "createAccount",
            "new_client_name",
            "new_client_city",
        ]

    def to_internal_value(self, data):
        if hasattr(data, "dict"):
            data = data.dict()
        else:
            data = dict(data)

        # Prevent callers from injecting internal quick-create fields directly
        data.pop("new_client_name", None)
        data.pop("new_client_city", None)

        # 1. Map clientId -> client_id
        if "client_id" not in data and "clientId" in data:
            data["client_id"] = data["clientId"]

        # 2. If client_id is not provided, check clientName / client_name (read-only lookup here;
        #    implicit Client creation happens transactionally inside create_project).
        client_name = data.get("clientName") or data.get("client_name")
        if "client_id" not in data and client_name is not None:
            trimmed_name = str(client_name).strip()
            if trimmed_name:
                client = Client.objects.filter(name__iexact=trimmed_name).first()
                if client:
                    data["client_id"] = client.pk
                else:
                    data["new_client_name"] = trimmed_name
                    city = data.get("city") or ""
                    data["new_client_city"] = str(city).strip() if isinstance(city, str) else ""

        # 3. Map progress -> progress_percent
        if "progress_percent" not in data and "progress" in data:
            data["progress_percent"] = data["progress"]

        # 4. Pack frontend fields into construction_metadata
        meta = data.get("construction_metadata")
        if meta is None or not isinstance(meta, dict):
            meta = {}
        else:
            meta = meta.copy()

        # Handle expectedDate aliases
        date_aliases = ["expectedDate", "expected_date", "expectedCompletion", "expected_completion"]
        exp_date = None
        for k in date_aliases:
            if k in data and data[k] is not None:
                exp_date = data[k]
                break
            if k in meta and meta[k] is not None:
                exp_date = meta[k]
                break
        if exp_date is not None:
            meta["expectedCompletion"] = exp_date
            meta["expectedDate"] = exp_date

        # Handle expectedTotalBudget aliases
        budget_aliases = ["expectedTotalBudget", "expected_total_budget", "budget", "total_budget"]
        exp_budget = None
        for k in budget_aliases:
            if k in data and data[k] is not None:
                exp_budget = data[k]
                break
            if k in meta and meta[k] is not None:
                exp_budget = meta[k]
                break
        if exp_budget is not None:
            meta["budget"] = exp_budget
            meta["expectedTotalBudget"] = exp_budget

        for fld in [
            "location",
            "city",
            "description",
            "startDate",
            "expectedCompletion",
            "expectedDate",
            "serviceTypes",
            "constructionDetails",
            "team",
            "budget",
            "expectedTotalBudget",
        ]:
            if fld in data and fld not in meta:
                meta[fld] = data[fld]

        if meta:
            data["construction_metadata"] = meta

        return super().to_internal_value(data)

    def validate(self, attrs):
        new_client_name = attrs.pop("new_client_name", None)
        new_client_city = attrs.pop("new_client_city", "")

        if "client" not in attrs:
            if new_client_name:
                attrs["_new_client_data"] = {
                    "name": new_client_name,
                    "city": new_client_city,
                }
            else:
                raise serializers.ValidationError({"client_id": ["This field is required."]})

        meta = attrs.get("construction_metadata")
        if isinstance(meta, dict):
            if "expectedDate" in meta or "expectedCompletion" in meta:
                raw_d = meta.get("expectedDate") if "expectedDate" in meta else meta.get("expectedCompletion")
                clean_d = validate_expected_date(raw_d)
                meta["expectedDate"] = clean_d
                meta["expectedCompletion"] = clean_d
            if "expectedTotalBudget" in meta or "budget" in meta:
                raw_b = meta.get("expectedTotalBudget") if "expectedTotalBudget" in meta else meta.get("budget")
                clean_b = validate_expected_total_budget(raw_b)
                meta["expectedTotalBudget"] = clean_b
                meta["budget"] = clean_b

        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError as DjangoValidationError
        from apps.accounts.models import User, UserRole

        account = attrs.pop("account", None)
        password = attrs.pop("password", None)
        create_account = attrs.pop("createAccount", False)
        account_email = attrs.pop("accountEmail", None)

        has_account_request = bool(account or password or create_account or account_email)

        if has_account_request:
            client = attrs.get("client")
            if client is not None and client.users.filter(role=UserRole.CLIENT).exists():
                raise serializers.ValidationError({
                    "account": ["A login account already exists for this client."]
                })

            email = None
            if isinstance(account, dict) and account.get("email"):
                email = str(account.get("email")).strip().lower()
            elif account_email:
                email = str(account_email).strip().lower()
            elif client is not None and client.email:
                email = str(client.email).strip().lower()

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
            resolved_name = (
                client.name
                if client is not None
                else attrs.get("_new_client_data", {}).get("name", "")
            )
            if resolved_name:
                parts = resolved_name.strip().split(None, 1)
                first_name = parts[0]
                if len(parts) > 1:
                    last_name = parts[1]

            attrs["_account_data"] = {
                "email": email,
                "password": pwd,
                "first_name": first_name,
                "last_name": last_name,
            }

        return attrs

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        return value

    def validate_status(self, value):
        valid_statuses = {choice[0] for choice in ProjectStatus.CHOICES}
        if value not in valid_statuses:
            raise serializers.ValidationError("Invalid project status.")
        return value

    def validate_progress_percent(self, value):
        if value is not None and (value < 0 or value > 100):
            raise serializers.ValidationError("Progress must be between 0 and 100.")
        return value

    def validate_construction_metadata(self, value):
        if value is None:
            return value
        encoded = json.dumps(value)
        if len(encoded.encode("utf-8")) > MAX_CONSTRUCTION_METADATA_BYTES:
            raise serializers.ValidationError("Construction metadata is too large.")
        return value


class ProjectUpdateSerializer(serializers.ModelSerializer):
    client_id = serializers.PrimaryKeyRelatedField(
        source="client",
        queryset=Client.objects.all(),
        required=False,
    )

    class Meta:
        model = Project
        fields = [
            "client_id",
            "name",
            "type",
            "status",
            "progress_percent",
            "construction_metadata",
        ]
        extra_kwargs = {
            "name": {"required": False},
            "type": {"required": False},
            "status": {"required": False},
            "progress_percent": {"required": False},
            "construction_metadata": {"required": False},
        }

    def to_internal_value(self, data):
        if hasattr(data, "dict"):
            data = data.dict()
        else:
            data = dict(data)

        if "client_id" not in data and "clientId" in data:
            data["client_id"] = data["clientId"]

        if "progress_percent" not in data and "progress" in data:
            data["progress_percent"] = data["progress"]

        meta = data.get("construction_metadata")
        if meta is None and self.instance and self.instance.construction_metadata:
            meta = self.instance.construction_metadata.copy()
        elif meta is None:
            meta = {}
        else:
            meta = meta.copy()

        has_meta_updates = False

        date_aliases = ["expectedDate", "expected_date", "expectedCompletion", "expected_completion"]
        for k in date_aliases:
            if k in data and data[k] is not None:
                meta["expectedDate"] = data[k]
                meta["expectedCompletion"] = data[k]
                has_meta_updates = True
                break

        budget_aliases = ["expectedTotalBudget", "expected_total_budget", "budget", "total_budget"]
        for k in budget_aliases:
            if k in data and data[k] is not None:
                meta["budget"] = data[k]
                meta["expectedTotalBudget"] = data[k]
                has_meta_updates = True
                break

        for fld in [
            "location",
            "city",
            "description",
            "startDate",
            "expectedCompletion",
            "expectedDate",
            "serviceTypes",
            "constructionDetails",
            "team",
            "budget",
            "expectedTotalBudget",
        ]:
            if fld in data:
                meta[fld] = data[fld]
                has_meta_updates = True

        if has_meta_updates:
            data["construction_metadata"] = meta

        return super().to_internal_value(data)

    def validate(self, attrs):
        meta = attrs.get("construction_metadata")
        if isinstance(meta, dict):
            if "expectedDate" in meta or "expectedCompletion" in meta:
                raw_d = meta.get("expectedDate") if "expectedDate" in meta else meta.get("expectedCompletion")
                clean_d = validate_expected_date(raw_d)
                meta["expectedDate"] = clean_d
                meta["expectedCompletion"] = clean_d
            if "expectedTotalBudget" in meta or "budget" in meta:
                raw_b = meta.get("expectedTotalBudget") if "expectedTotalBudget" in meta else meta.get("budget")
                clean_b = validate_expected_total_budget(raw_b)
                meta["expectedTotalBudget"] = clean_b
                meta["budget"] = clean_b
        return attrs

    def validate_name(self, value):
        if value is not None:
            value = value.strip()
            if not value:
                raise serializers.ValidationError("Name cannot be blank.")
        return value

    def validate_status(self, value):
        if value is None:
            return value
        valid_statuses = {choice[0] for choice in ProjectStatus.CHOICES}
        if value not in valid_statuses:
            raise serializers.ValidationError("Invalid project status.")
        return value

    def validate_progress_percent(self, value):
        if value is not None and (value < 0 or value > 100):
            raise serializers.ValidationError("Progress must be between 0 and 100.")
        return value

    def validate_construction_metadata(self, value):
        if value is None:
            return value
        encoded = json.dumps(value)
        if len(encoded.encode("utf-8")) > MAX_CONSTRUCTION_METADATA_BYTES:
            raise serializers.ValidationError("Construction metadata is too large.")
        return value


class InvoiceSerializer(serializers.ModelSerializer):
    projectId = serializers.IntegerField(source="project.id", read_only=True)
    projectName = serializers.CharField(source="project.name", read_only=True)
    clientId = serializers.IntegerField(source="project.client_id", read_only=True)
    clientName = serializers.CharField(source="project.client.name", read_only=True)
    invoiceNumber = serializers.CharField(source="invoice_number", read_only=True)
    issuedDate = serializers.DateField(source="issued_date", read_only=True)
    dueDate = serializers.DateField(source="due_date", read_only=True)
    status = serializers.SerializerMethodField()
    isOverdue = serializers.SerializerMethodField()
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)
    isDeleted = serializers.BooleanField(source="is_deleted", read_only=True)
    deletedAt = serializers.DateTimeField(source="deleted_at", read_only=True, allow_null=True)
    deletedBy = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id",
            "projectId",
            "projectName",
            "clientId",
            "clientName",
            "invoiceNumber",
            "amount",
            "issuedDate",
            "dueDate",
            "status",
            "isOverdue",
            "notes",
            "createdAt",
            "updatedAt",
            "isDeleted",
            "deletedAt",
            "deletedBy",
        ]
        read_only_fields = fields

    def get_status(self, obj):
        from apps.projects.finance_calculations import get_invoice_display_status

        return get_invoice_display_status(obj)

    def get_isOverdue(self, obj):
        from apps.projects.finance_calculations import is_invoice_overdue

        return is_invoice_overdue(obj)

    def get_deletedBy(self, obj):
        if obj.deleted_by:
            return obj.deleted_by.email
        return None


class ClientInvoiceSerializer(serializers.ModelSerializer):
    """
    Client-safe invoice serializer.
    Excludes internal notes, soft deletion markers, and administrative audit fields.
    """
    projectId = serializers.IntegerField(source="project.id", read_only=True)
    projectName = serializers.CharField(source="project.name", read_only=True)
    clientId = serializers.IntegerField(source="project.client_id", read_only=True)
    clientName = serializers.CharField(source="project.client.name", read_only=True)
    invoiceNumber = serializers.CharField(source="invoice_number", read_only=True)
    issuedDate = serializers.DateField(source="issued_date", read_only=True)
    dueDate = serializers.DateField(source="due_date", read_only=True)
    status = serializers.SerializerMethodField()
    isOverdue = serializers.SerializerMethodField()
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id",
            "projectId",
            "projectName",
            "clientId",
            "clientName",
            "invoiceNumber",
            "amount",
            "issuedDate",
            "dueDate",
            "status",
            "isOverdue",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields

    def get_status(self, obj):
        from apps.projects.finance_calculations import get_invoice_display_status

        return get_invoice_display_status(obj)

    def get_isOverdue(self, obj):
        from apps.projects.finance_calculations import is_invoice_overdue

        return is_invoice_overdue(obj)



class InvoiceWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invoice
        fields = [
            "invoice_number",
            "amount",
            "issued_date",
            "due_date",
            "status",
            "notes",
        ]

    def validate_amount(self, value):
        if value < 0:
            raise serializers.ValidationError("Amount must be non-negative.")
        return value

    def validate_status(self, value):
        valid_statuses = {choice[0] for choice in InvoiceStatus.CHOICES}
        if value not in valid_statuses:
            raise serializers.ValidationError("Invalid invoice status.")
        return value

    def validate(self, attrs):
        issued_date = attrs.get("issued_date")
        due_date = attrs.get("due_date")
        if self.instance is not None:
            issued_date = issued_date if issued_date is not None else self.instance.issued_date
            due_date = due_date if due_date is not None else self.instance.due_date
        if issued_date and due_date and due_date < issued_date:
            raise serializers.ValidationError({"due_date": ["Due date cannot be before issued date."]})
        return attrs


class ExpenseSerializer(serializers.ModelSerializer):
    projectId = serializers.IntegerField(source="project.id", read_only=True)
    projectName = serializers.CharField(source="project.name", read_only=True)
    expenseDate = serializers.DateField(source="expense_date", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)
    isDeleted = serializers.BooleanField(source="is_deleted", read_only=True)
    deletedAt = serializers.DateTimeField(source="deleted_at", read_only=True, allow_null=True)
    deletedBy = serializers.SerializerMethodField()

    class Meta:
        model = Expense
        fields = [
            "id",
            "projectId",
            "projectName",
            "category",
            "description",
            "amount",
            "expenseDate",
            "notes",
            "createdAt",
            "updatedAt",
            "isDeleted",
            "deletedAt",
            "deletedBy",
        ]
        read_only_fields = fields

    def get_deletedBy(self, obj):
        if obj.deleted_by:
            return obj.deleted_by.email
        return None



class ExpenseWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Expense
        fields = [
            "category",
            "description",
            "amount",
            "expense_date",
            "notes",
        ]

    def validate_description(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Description is required.")
        return value

    def validate_amount(self, value):
        if value < 0:
            raise serializers.ValidationError("Amount must be non-negative.")
        return value


class PaymentSerializer(serializers.ModelSerializer):
    projectId = serializers.IntegerField(source="project.id", read_only=True)
    projectName = serializers.CharField(source="project.name", read_only=True)
    invoiceId = serializers.SerializerMethodField()
    paymentDate = serializers.DateField(source="payment_date", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)
    isDeleted = serializers.BooleanField(source="is_deleted", read_only=True)
    deletedAt = serializers.DateTimeField(source="deleted_at", read_only=True, allow_null=True)
    deletedBy = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            "id",
            "projectId",
            "projectName",
            "invoiceId",
            "amount",
            "paymentDate",
            "reference",
            "notes",
            "createdAt",
            "updatedAt",
            "isDeleted",
            "deletedAt",
            "deletedBy",
        ]
        read_only_fields = fields

    def get_invoiceId(self, obj):
        return obj.invoice_id

    def get_deletedBy(self, obj):
        if obj.deleted_by:
            return obj.deleted_by.email
        return None


class ClientPaymentSerializer(serializers.ModelSerializer):
    """
    Client-safe payment serializer.
    Exposes only approved fields needed by client portal.
    Excludes internal notes, soft deletion markers, and administrative audit fields.
    """
    projectId = serializers.IntegerField(source="project.id", read_only=True)
    projectName = serializers.CharField(source="project.name", read_only=True)
    invoiceId = serializers.SerializerMethodField()
    paymentDate = serializers.DateField(source="payment_date", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "projectId",
            "projectName",
            "invoiceId",
            "amount",
            "paymentDate",
            "reference",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields

    def get_invoiceId(self, obj):
        return obj.invoice_id



class PaymentWriteSerializer(serializers.ModelSerializer):
    invoice_id = serializers.PrimaryKeyRelatedField(
        source="invoice",
        queryset=Invoice.objects.filter(project__is_deleted=False),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Payment
        fields = [
            "invoice_id",
            "amount",
            "payment_date",
            "reference",
            "notes",
        ]
        extra_kwargs = {
            "invoice_id": {"required": False},
        }

    def validate_amount(self, value):
        if value < 0:
            raise serializers.ValidationError("Amount must be non-negative.")
        return value


class ProjectFinanceSummarySerializer(serializers.Serializer):
    invoiceTotal = serializers.DecimalField(source="invoice_total", max_digits=14, decimal_places=2)
    expenseTotal = serializers.DecimalField(source="expense_total", max_digits=14, decimal_places=2)
    paymentTotal = serializers.DecimalField(source="payment_total", max_digits=14, decimal_places=2)
    paidAmount = serializers.DecimalField(source="paid_amount", max_digits=14, decimal_places=2)
    outstandingAmount = serializers.DecimalField(source="outstanding_amount", max_digits=14, decimal_places=2)
    pendingInvoiceTotal = serializers.DecimalField(source="pending_invoice_total", max_digits=14, decimal_places=2)
    overdueInvoiceCount = serializers.IntegerField(source="overdue_invoice_count")
    overdueInvoiceAmount = serializers.DecimalField(source="overdue_invoice_amount", max_digits=14, decimal_places=2)

class ClientProjectFinanceSummarySerializer(serializers.Serializer):
    """
    Client-safe finance summary serializer.
    Permits strictly and only the approved allowlist:
    - invoiceTotal
    - paidAmount
    - outstandingAmount
    - pendingInvoiceTotal
    """
    invoiceTotal = serializers.DecimalField(source="invoice_total", max_digits=14, decimal_places=2)
    paidAmount = serializers.DecimalField(source="paid_amount", max_digits=14, decimal_places=2)
    outstandingAmount = serializers.DecimalField(source="outstanding_amount", max_digits=14, decimal_places=2)
    pendingInvoiceTotal = serializers.DecimalField(source="pending_invoice_total", max_digits=14, decimal_places=2)


class GlobalFinanceProjectSummarySerializer(ProjectFinanceSummarySerializer):
    projectId = serializers.IntegerField(source="project_id")
    projectName = serializers.CharField(source="project_name")
    clientId = serializers.IntegerField(source="client_id")
    clientName = serializers.CharField(source="client_name")


class GlobalFinanceSummarySerializer(ProjectFinanceSummarySerializer):
    projects = GlobalFinanceProjectSummarySerializer(many=True)


class ClientGlobalFinanceProjectSummarySerializer(ClientProjectFinanceSummarySerializer):
    projectId = serializers.IntegerField(source="project_id")
    projectName = serializers.CharField(source="project_name")


class ClientGlobalFinanceSummarySerializer(ClientProjectFinanceSummarySerializer):
    projects = ClientGlobalFinanceProjectSummarySerializer(many=True)





class ProjectMilestoneSummarySerializer(serializers.Serializer):
    total = serializers.IntegerField()
    upcoming = serializers.IntegerField()
    inProgress = serializers.IntegerField(source="in_progress")
    completed = serializers.IntegerField()
    delayed = serializers.IntegerField()


class ProjectProgressSerializer(serializers.Serializer):
    projectId = serializers.IntegerField(source="project_id")
    projectName = serializers.CharField(source="project_name")
    status = serializers.CharField()
    isActive = serializers.BooleanField(source="is_active")
    progress = serializers.IntegerField(source="progress_percent", allow_null=True)
    milestoneSummary = ProjectMilestoneSummarySerializer(source="milestone_summary")


class ProjectProgressUpdateSerializer(serializers.Serializer):
    progress_percent = serializers.IntegerField(min_value=0, max_value=100)


class ProjectScopedMilestoneCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    milestone_date = serializers.DateField()
    status = serializers.ChoiceField(
        choices=MilestoneStatus.CHOICES,
        required=False,
        default=MilestoneStatus.DEFAULT,
    )
    calendar_event_id = serializers.PrimaryKeyRelatedField(
        source="calendar_event",
        queryset=CalendarEvent.objects.all(),
        required=False,
        allow_null=True,
    )

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Title is required.")
        return value

    def validate(self, attrs):
        project = self.context.get("project")
        if project is None:
            raise serializers.ValidationError({"non_field_errors": ["Project context is required."]})

        calendar_event = attrs.get("calendar_event")
        if calendar_event is not None and calendar_event.project_id != project.pk:
            raise serializers.ValidationError(
                {"calendar_event_id": ["Calendar event must belong to the same project."]}
            )

        attrs["project"] = project
        return attrs


class ProjectActivitySerializer(serializers.ModelSerializer):
    """
    Serializes AuditLog records for a specific Project and its child entities.
    Maps audit events to UI activity structure with safe fallbacks and human-readable labels.
    Supports client-safe serialization (hiding staff emails, internal diffs, and IPs).
    """

    projectId = serializers.SerializerMethodField()
    user = serializers.SerializerMethodField()
    userName = serializers.SerializerMethodField()
    action = serializers.SerializerMethodField()
    title = serializers.SerializerMethodField()
    timestamp = serializers.DateTimeField(source="created_at", format="%Y-%m-%dT%H:%M:%SZ")
    details = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "projectId",
            "user",
            "userName",
            "action",
            "title",
            "timestamp",
            "details",
            "description",
        ]
        read_only_fields = fields

    def get_projectId(self, obj):
        project_id = self.context.get("project_id")
        if project_id is not None:
            try:
                return int(project_id)
            except (ValueError, TypeError):
                return project_id
        try:
            return int(obj.entity_id)
        except (ValueError, TypeError):
            return obj.entity_id

    def _get_user_display(self, obj):
        is_client = self.context.get("is_client", False)
        if not obj.user:
            return "System"

        if is_client:
            user_role = getattr(obj.user, "role", None)
            if user_role == UserRole.CLIENT:
                full_name = obj.user.get_full_name() if hasattr(obj.user, "get_full_name") else ""
                return full_name.strip() or "Client"
            first_name = getattr(obj.user, "first_name", "") or ""
            if first_name.strip():
                return f"{first_name.strip()} (Studio Team)"
            return "Studio Team"

        full_name = obj.user.get_full_name() if hasattr(obj.user, "get_full_name") else ""
        if full_name and full_name.strip():
            return full_name.strip()
        return obj.user.email or "System"

    def get_user(self, obj):
        return self._get_user_display(obj)

    def get_userName(self, obj):
        return self._get_user_display(obj)

    def _get_action_label(self, obj):
        act = (obj.action or "").upper()
        old_val = obj.old_value or {}
        new_val = obj.new_value or {}
        etype = getattr(obj, "entity_type", "")

        if etype == "Project":
            if act == "CREATE":
                return "Project created"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return "Project restored"
                if "progress_percent" in new_val and set(new_val.keys()) <= {"project_id", "progress_percent"}:
                    return "Progress updated"
                if old_val.get("status") and new_val.get("status") and old_val.get("status") != new_val.get("status"):
                    return "Project status updated"
                return "Project updated"
            if act == "DELETE":
                if old_val.get("permanent_deleted"):
                    return "Project permanently deleted"
                return "Project deleted"
            return f"Project {act.lower()}" if act else "Project activity"

        if etype == "Document":
            if act == "CREATE":
                doc_type = new_val.get("document_type")
                if doc_type == "site_photo":
                    return "Site photo uploaded"
                return "Document uploaded"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return "Document restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return "Document deleted"
                return "Document updated"
            if act == "DELETE":
                return "Document deleted"
            return f"Document {act.lower()}"

        if etype == "Design":
            if act == "CREATE":
                return "Design drawing added"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return "Design drawing restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return "Design drawing deleted"
                if old_val.get("status") and new_val.get("status") and old_val.get("status") != new_val.get("status"):
                    return "Design status updated"
                return "Design drawing updated"
            if act == "DELETE":
                return "Design drawing deleted"
            return f"Design {act.lower()}"

        if etype == "Invoice":
            if act == "CREATE":
                return "Invoice issued"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return "Invoice restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return "Invoice deleted"
                if old_val.get("status") and new_val.get("status") and old_val.get("status") != new_val.get("status"):
                    return "Invoice status updated"
                return "Invoice updated"
            if act == "DELETE":
                return "Invoice deleted"
            return f"Invoice {act.lower()}"

        if etype == "Payment":
            if act == "CREATE":
                return "Payment recorded"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return "Payment restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return "Payment deleted"
                return "Payment updated"
            if act == "DELETE":
                return "Payment deleted"
            return f"Payment {act.lower()}"

        if etype == "ProjectMilestone":
            if act == "CREATE":
                return "Milestone created"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return "Milestone restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return "Milestone deleted"
                if old_val.get("status") and new_val.get("status") and old_val.get("status") != new_val.get("status"):
                    return "Milestone status updated"
                return "Milestone updated"
            if act == "DELETE":
                return "Milestone deleted"
            return f"Milestone {act.lower()}"

        if etype == "BOQ":
            if act == "CREATE":
                return "BOQ created"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return "BOQ restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return "BOQ deleted"
                return "BOQ updated"
            if act == "DELETE":
                return "BOQ deleted"
            return f"BOQ {act.lower()}"

        if etype == "Quotation":
            if act == "CREATE":
                return "Quotation created"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return "Quotation restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return "Quotation deleted"
                if old_val.get("status") and new_val.get("status") and old_val.get("status") != new_val.get("status"):
                    return "Quotation status updated"
                return "Quotation updated"
            if act == "DELETE":
                return "Quotation deleted"
            return f"Quotation {act.lower()}"

        if etype == "ClientQuery":
            if act == "CREATE":
                return "Query created"
            if act == "UPDATE":
                return "Query status updated"
            return f"Query {act.lower()}"

        return f"{etype} {act.lower()}" if act else f"{etype} activity"

    def get_action(self, obj):
        return self._get_action_label(obj)

    def get_title(self, obj):
        return self._get_action_label(obj)

    def _get_details(self, obj):
        act = (obj.action or "").upper()
        old_val = obj.old_value or {}
        new_val = obj.new_value or {}
        etype = getattr(obj, "entity_type", "")
        is_client = self.context.get("is_client", False)

        if etype == "Project":
            if act == "CREATE":
                name = new_val.get("name")
                return f"Project '{name}' created" if name else "Project record created"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return "Project restored from Recycle Bin"
                if "progress_percent" in new_val and "progress_percent" in old_val:
                    return f"Progress updated from {old_val.get('progress_percent')}% to {new_val.get('progress_percent')}%"
                if "progress_percent" in new_val:
                    return f"Progress set to {new_val.get('progress_percent')}%"
                if old_val.get("status") and new_val.get("status") and old_val.get("status") != new_val.get("status"):
                    return f"Status changed from {old_val.get('status')} to {new_val.get('status')}"
                return "Project details updated"
            if act == "DELETE":
                if old_val.get("permanent_deleted"):
                    return "Project permanently deleted"
                return "Project moved to Recycle Bin"
            return None

        if etype == "Document":
            name = (
                new_val.get("name")
                or old_val.get("name")
                or new_val.get("original_filename")
                or old_val.get("original_filename")
            )
            doc_type = (
                new_val.get("document_type") or old_val.get("document_type") or "document"
            ).replace("_", " ").title()
            if act == "CREATE":
                return f"{doc_type} '{name}' uploaded" if name else f"{doc_type} uploaded"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return f"{doc_type} '{name}' restored from Recycle Bin" if name else f"{doc_type} restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return f"{doc_type} '{name}' moved to Recycle Bin" if name else f"{doc_type} deleted"
                if old_val.get("status") and new_val.get("status") and old_val.get("status") != new_val.get("status"):
                    return f"{doc_type} status changed from {old_val.get('status')} to {new_val.get('status')}"
                return f"{doc_type} '{name}' details updated" if name else f"{doc_type} updated"
            if act == "DELETE":
                return f"{doc_type} '{name}' permanently deleted" if name else f"{doc_type} deleted"
            return None

        if etype == "Design":
            name = (
                new_val.get("name")
                or old_val.get("name")
                or new_val.get("original_filename")
                or old_val.get("original_filename")
            )
            version = new_val.get("version_label") or old_val.get("version_label")
            version_str = f" (v{version})" if version else ""
            if act == "CREATE":
                return f"Design drawing '{name}'{version_str} added" if name else f"Design drawing{version_str} added"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return f"Design drawing '{name}' restored from Recycle Bin" if name else "Design drawing restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return f"Design drawing '{name}' moved to Recycle Bin" if name else "Design drawing deleted"
                if old_val.get("status") and new_val.get("status") and old_val.get("status") != new_val.get("status"):
                    return f"Design drawing status changed from {old_val.get('status')} to {new_val.get('status')}"
                return f"Design drawing '{name}'{version_str} updated" if name else f"Design drawing{version_str} updated"
            if act == "DELETE":
                return f"Design drawing '{name}' deleted" if name else "Design drawing deleted"
            return None

        if etype == "Invoice":
            inv_num = new_val.get("invoice_number") or old_val.get("invoice_number")
            amount = new_val.get("amount") or old_val.get("amount")
            inv_label = f"Invoice #{inv_num}" if inv_num else "Invoice"
            if act == "CREATE":
                return f"{inv_label} issued for ₹{amount}" if amount else f"{inv_label} issued"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return f"{inv_label} restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return f"{inv_label} moved to Recycle Bin"
                if old_val.get("status") and new_val.get("status") and old_val.get("status") != new_val.get("status"):
                    return f"{inv_label} status changed from {old_val.get('status')} to {new_val.get('status')}"
                return f"{inv_label} details updated"
            if act == "DELETE":
                return f"{inv_label} deleted"
            return None

        if etype == "Payment":
            amount = new_val.get("amount") or old_val.get("amount")
            ref = new_val.get("reference") or old_val.get("reference")
            ref_str = f" (Ref: {ref})" if ref and not is_client else ""
            if act == "CREATE":
                return f"Payment of ₹{amount} recorded{ref_str}" if amount else f"Payment recorded{ref_str}"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return "Payment restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return "Payment moved to Recycle Bin"
                return "Payment details updated"
            if act == "DELETE":
                return "Payment deleted"
            return None

        if etype == "ProjectMilestone":
            title = new_val.get("title") or old_val.get("title")
            title_str = f" '{title}'" if title else ""
            if act == "CREATE":
                return f"Milestone{title_str} created"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return f"Milestone{title_str} restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return f"Milestone{title_str} moved to Recycle Bin"
                if old_val.get("status") and new_val.get("status") and old_val.get("status") != new_val.get("status"):
                    return f"Milestone{title_str} status changed from {old_val.get('status')} to {new_val.get('status')}"
                return f"Milestone{title_str} details updated"
            if act == "DELETE":
                return f"Milestone{title_str} deleted"
            return None

        if etype == "BOQ":
            if act == "CREATE":
                return "Bill of Quantities (BOQ) created"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return "BOQ restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return "BOQ moved to Recycle Bin"
                return "BOQ details updated"
            if act == "DELETE":
                return "BOQ deleted"
            return None

        if etype == "Quotation":
            title = new_val.get("title") or old_val.get("title")
            title_str = f" '{title}'" if title else ""
            if act == "CREATE":
                return f"Quotation{title_str} created"
            if act == "UPDATE":
                if old_val.get("is_deleted") and not new_val.get("is_deleted"):
                    return f"Quotation{title_str} restored"
                if not old_val.get("is_deleted") and new_val.get("is_deleted"):
                    return f"Quotation{title_str} moved to Recycle Bin"
                if old_val.get("status") and new_val.get("status") and old_val.get("status") != new_val.get("status"):
                    return f"Quotation{title_str} status changed from {old_val.get('status')} to {new_val.get('status')}"
                return f"Quotation{title_str} details updated"
            if act == "DELETE":
                return f"Quotation{title_str} deleted"
            return None

        if etype == "ClientQuery":
            subject = new_val.get("subject") or old_val.get("subject") or ""
            subj_str = f" '{subject}'" if subject else ""
            if act == "CREATE":
                return f"Query{subj_str} created"
            if act == "UPDATE":
                status_val = new_val.get("status")
                if status_val:
                    return f"Query{subj_str} status updated to {status_val}"
                return f"Query{subj_str} details updated"
            return None

        return None

    def get_details(self, obj):
        return self._get_details(obj)

    def get_description(self, obj):
        return self._get_details(obj) or ""


class ClientQueryCommentSerializer(serializers.ModelSerializer):
    queryId = serializers.IntegerField(source="query_id", read_only=True)
    author = serializers.SerializerMethodField()
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = ClientQueryComment
        fields = [
            "id",
            "queryId",
            "author",
            "content",
            "visibility",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = ["id", "queryId", "author", "createdAt", "updatedAt"]

    def get_author(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None) or self.context.get("user")
        is_client = getattr(user, "role", None) == UserRole.CLIENT

        author = obj.author
        if not author:
            return {"id": None, "name": "System", "role": "system"}

        author_role = getattr(author, "role", None)
        if is_client and author_role != UserRole.CLIENT:
            first_name = getattr(author, "first_name", "") or ""
            display_name = f"{first_name.strip()} (Studio Team)" if first_name.strip() else "Studio Team"
            return {
                "id": author.pk,
                "name": display_name,
                "role": "staff",
            }

        full_name = author.get_full_name() if hasattr(author, "get_full_name") else ""
        display_name = full_name.strip() or author.email
        return {
            "id": author.pk,
            "name": display_name,
            "email": author.email,
            "role": author_role or ("admin" if author.is_staff else "client"),
        }


class ClientQueryCommentWriteSerializer(serializers.Serializer):
    content = serializers.CharField()
    visibility = serializers.CharField(required=False, default=CommentVisibility.CLIENT_VISIBLE)

    def validate_content(self, value):
        val = value.strip()
        if not val:
            raise serializers.ValidationError("Comment content cannot be empty.")
        return val

    def validate_visibility(self, value):
        val = str(value).strip().lower()
        valid = dict(CommentVisibility.CHOICES)
        if val not in valid:
            raise serializers.ValidationError(f"Invalid visibility '{value}'.")
        return val


class ClientQueryCommentUpdateSerializer(serializers.Serializer):
    content = serializers.CharField(required=True)
    visibility = serializers.CharField(required=False, allow_null=True, default=None)

    def validate_content(self, value):
        val = value.strip()
        if not val:
            raise serializers.ValidationError("Comment content cannot be empty.")
        return val

    def validate_visibility(self, value):
        if value is None:
            return None
        val = str(value).strip().lower()
        valid = dict(CommentVisibility.CHOICES)
        if val not in valid:
            raise serializers.ValidationError(f"Invalid visibility '{value}'.")
        return val


class ClientQuerySerializer(serializers.ModelSerializer):
    projectId = serializers.IntegerField(source="project_id", read_only=True)
    projectName = serializers.CharField(source="project.name", read_only=True)
    createdBy = serializers.SerializerMethodField()
    resolvedBy = serializers.SerializerMethodField()
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)
    resolvedAt = serializers.DateTimeField(source="resolved_at", read_only=True)
    commentsCount = serializers.SerializerMethodField()
    comments = serializers.SerializerMethodField()

    class Meta:
        model = ClientQuery
        fields = [
            "id",
            "projectId",
            "projectName",
            "subject",
            "description",
            "status",
            "createdBy",
            "resolvedAt",
            "resolvedBy",
            "commentsCount",
            "comments",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields

    def _sanitize_user(self, user_obj):
        if not user_obj:
            return None
        request = self.context.get("request")
        current_user = getattr(request, "user", None) or self.context.get("user")
        is_client = getattr(current_user, "role", None) == UserRole.CLIENT

        role = getattr(user_obj, "role", None)
        if is_client and role != UserRole.CLIENT:
            first_name = getattr(user_obj, "first_name", "") or ""
            display_name = f"{first_name.strip()} (Studio Team)" if first_name.strip() else "Studio Team"
            return {
                "id": user_obj.pk,
                "name": display_name,
                "role": "staff",
            }

        full_name = user_obj.get_full_name() if hasattr(user_obj, "get_full_name") else ""
        return {
            "id": user_obj.pk,
            "name": full_name.strip() or user_obj.email,
            "email": user_obj.email,
            "role": role or ("admin" if user_obj.is_staff else "client"),
        }

    def get_createdBy(self, obj):
        return self._sanitize_user(obj.created_by)

    def get_resolvedBy(self, obj):
        return self._sanitize_user(obj.resolved_by)

    def get_commentsCount(self, obj):
        request = self.context.get("request")
        current_user = getattr(request, "user", None) or self.context.get("user")
        is_client = getattr(current_user, "role", None) == UserRole.CLIENT

        qs = obj.comments.filter(is_deleted=False)
        if is_client:
            qs = qs.filter(visibility=CommentVisibility.CLIENT_VISIBLE)
        return qs.count()

    def get_comments(self, obj):
        if not self.context.get("include_comments", False):
            return None
        request = self.context.get("request")
        current_user = getattr(request, "user", None) or self.context.get("user")
        is_client = getattr(current_user, "role", None) == UserRole.CLIENT

        qs = obj.comments.filter(is_deleted=False).select_related("author").order_by("created_at", "id")
        if is_client:
            qs = qs.filter(visibility=CommentVisibility.CLIENT_VISIBLE)
        return ClientQueryCommentSerializer(qs, many=True, context=self.context).data


class ClientQueryWriteSerializer(serializers.Serializer):
    subject = serializers.CharField(max_length=255)
    description = serializers.CharField()

    def validate_subject(self, value):
        val = value.strip()
        if not val:
            raise serializers.ValidationError("Subject is required.")
        return val

    def validate_description(self, value):
        val = value.strip()
        if not val:
            raise serializers.ValidationError("Description is required.")
        return val


class ClientQueryStatusUpdateSerializer(serializers.Serializer):
    status = serializers.CharField()

    def validate_status(self, value):
        val = str(value).strip().lower()
        valid = dict(QueryStatus.CHOICES)
        if val not in valid:
            raise serializers.ValidationError(f"Invalid status '{value}'.")
        return val

class ClientQueryUpdateSerializer(serializers.Serializer):
    subject = serializers.CharField(max_length=255, required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_null=True)
    content = serializers.CharField(required=False, allow_null=True)

    def validate_subject(self, value):
        if value is None:
            return None
        val = value.strip()
        if not val:
            raise serializers.ValidationError("Subject cannot be empty.")
        return val

    def validate_description(self, value):
        if value is None:
            return None
        val = value.strip()
        if not val:
            raise serializers.ValidationError("Description cannot be empty.")
        return val

    def validate_content(self, value):
        if value is None:
            return None
        val = value.strip()
        if not val:
            raise serializers.ValidationError("Query content cannot be empty.")
        return val

    def validate(self, attrs):
        desc = attrs.get("description")
        content = attrs.get("content")
        if desc is None and content is not None:
            attrs["description"] = content

        subj = attrs.get("subject")
        final_desc = attrs.get("description")

        if subj is None and final_desc is None:
            raise serializers.ValidationError({
                "description": ["Query content cannot be empty."]
            })
        return attrs


class ProjectTaskSerializer(serializers.ModelSerializer):
    projectId = serializers.IntegerField(source="project_id", read_only=True)
    dueDate = serializers.DateField(source="due_date", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = ProjectTask
        fields = [
            "id",
            "project",
            "projectId",
            "title",
            "description",
            "column",
            "priority",
            "assignee",
            "due_date",
            "dueDate",
            "order",
            "created_at",
            "updated_at",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields


class ProjectTaskCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    column = serializers.ChoiceField(
        choices=TaskColumn.CHOICES,
        required=False,
        default=TaskColumn.TODO,
    )
    priority = serializers.ChoiceField(
        choices=TaskPriority.CHOICES,
        required=False,
        default=TaskPriority.MEDIUM,
    )
    assignee = serializers.CharField(
        max_length=255,
        required=False,
        allow_blank=True,
        default="",
    )
    due_date = serializers.DateField(
        required=False,
        allow_null=True,
        default=None,
    )
    order = serializers.IntegerField(
        required=False,
        min_value=0,
        default=0,
    )

    def to_internal_value(self, data):
        if hasattr(data, "copy"):
            data = data.copy()
        else:
            data = dict(data)
        if "dueDate" in data and "due_date" not in data:
            data["due_date"] = data["dueDate"]
        return super().to_internal_value(data)

    def validate_title(self, value):
        val = value.strip()
        if not val:
            raise serializers.ValidationError("Title cannot be blank.")
        return val

    def validate(self, attrs):
        if "title" in attrs and isinstance(attrs["title"], str):
            attrs["title"] = attrs["title"].strip()
        if "description" in attrs and isinstance(attrs["description"], str):
            attrs["description"] = attrs["description"].strip()
        if "assignee" in attrs and isinstance(attrs["assignee"], str):
            attrs["assignee"] = attrs["assignee"].strip()

        # Prevent arbitrary client ownership or bypassing project scoping
        attrs.pop("project", None)
        attrs.pop("project_id", None)
        attrs.pop("projectId", None)
        return attrs


class ProjectTaskUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    column = serializers.ChoiceField(choices=TaskColumn.CHOICES, required=False)
    priority = serializers.ChoiceField(choices=TaskPriority.CHOICES, required=False)
    assignee = serializers.CharField(max_length=255, required=False, allow_blank=True)
    due_date = serializers.DateField(required=False, allow_null=True)
    order = serializers.IntegerField(required=False, min_value=0)

    def to_internal_value(self, data):
        if hasattr(data, "copy"):
            data = data.copy()
        else:
            data = dict(data)
        if "dueDate" in data and "due_date" not in data:
            data["due_date"] = data["dueDate"]
        return super().to_internal_value(data)

    def validate_title(self, value):
        val = value.strip()
        if not val:
            raise serializers.ValidationError("Title cannot be blank.")
        return val

    def validate(self, attrs):
        initial_data = getattr(self, "initial_data", {})
        if "project" in initial_data or "project_id" in initial_data or "projectId" in initial_data:
            raise serializers.ValidationError({
                "project": ["Changing the project of an existing task is not allowed."]
            })

        if "title" in attrs and isinstance(attrs["title"], str):
            attrs["title"] = attrs["title"].strip()
        if "description" in attrs and isinstance(attrs["description"], str):
            attrs["description"] = attrs["description"].strip()
        if "assignee" in attrs and isinstance(attrs["assignee"], str):
            attrs["assignee"] = attrs["assignee"].strip()

        return attrs


class SiteIssueSerializer(serializers.ModelSerializer):
    projectId = serializers.IntegerField(source="project_id", read_only=True)
    dueDate = serializers.DateField(source="due_date", read_only=True)
    resolvedAt = serializers.DateTimeField(source="resolved_at", read_only=True)
    resolvedBy = serializers.SerializerMethodField()
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = SiteIssue
        fields = [
            "id",
            "project",
            "projectId",
            "title",
            "description",
            "priority",
            "status",
            "assignee",
            "due_date",
            "dueDate",
            "resolved_at",
            "resolvedAt",
            "resolved_by",
            "resolvedBy",
            "created_at",
            "updated_at",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields

    def get_resolvedBy(self, obj):
        if not obj.resolved_by:
            return None
        user = obj.resolved_by
        full_name = user.get_full_name().strip() if hasattr(user, "get_full_name") else ""
        if not full_name:
            first_name = (getattr(user, "first_name", "") or "").strip()
            last_name = (getattr(user, "last_name", "") or "").strip()
            full_name = f"{first_name} {last_name}".strip()

        # Resolution display name: full_name -> role display -> neutral "Unknown user"
        # Never fall back to email address as display label
        if full_name:
            display_name = full_name
        elif getattr(user, "role", ""):
            display_name = user.get_role_display() if hasattr(user, "get_role_display") else user.role.capitalize()
        else:
            display_name = "Unknown user"

        return {
            "id": user.pk,
            "email": user.email,
            "name": display_name,
            "full_name": display_name,
            "fullName": display_name,
            "first_name": getattr(user, "first_name", "") or "",
            "last_name": getattr(user, "last_name", "") or "",
            "role": getattr(user, "role", "") or "",
        }


class SiteIssueCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    priority = serializers.ChoiceField(
        choices=IssuePriority.CHOICES,
        required=False,
        default=IssuePriority.MEDIUM,
    )
    status = serializers.ChoiceField(
        choices=IssueStatus.CHOICES,
        required=False,
        default=IssueStatus.OPEN,
    )
    assignee = serializers.CharField(
        max_length=255,
        required=False,
        allow_blank=True,
        default="",
    )
    due_date = serializers.DateField(
        required=False,
        allow_null=True,
        default=None,
    )

    def to_internal_value(self, data):
        if hasattr(data, "copy"):
            data = data.copy()
        else:
            data = dict(data)
        if "dueDate" in data and "due_date" not in data:
            data["due_date"] = data["dueDate"]
        return super().to_internal_value(data)

    def validate_title(self, value):
        val = value.strip()
        if not val:
            raise serializers.ValidationError("Title cannot be blank.")
        return val

    def validate(self, attrs):
        initial_data = getattr(self, "initial_data", {})
        if "resolved_at" in initial_data or "resolvedAt" in initial_data:
            raise serializers.ValidationError({
                "resolved_at": ["Controlling resolution timestamp directly is not allowed."]
            })
        if "resolved_by" in initial_data or "resolvedBy" in initial_data:
            raise serializers.ValidationError({
                "resolved_by": ["Controlling resolver directly is not allowed."]
            })

        if "title" in attrs and isinstance(attrs["title"], str):
            attrs["title"] = attrs["title"].strip()
        if "description" in attrs and isinstance(attrs["description"], str):
            attrs["description"] = attrs["description"].strip()
        if "assignee" in attrs and isinstance(attrs["assignee"], str):
            attrs["assignee"] = attrs["assignee"].strip()

        attrs.pop("project", None)
        attrs.pop("project_id", None)
        attrs.pop("projectId", None)
        return attrs


class SiteIssueUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    priority = serializers.ChoiceField(choices=IssuePriority.CHOICES, required=False)
    status = serializers.ChoiceField(choices=IssueStatus.CHOICES, required=False)
    assignee = serializers.CharField(max_length=255, required=False, allow_blank=True)
    due_date = serializers.DateField(required=False, allow_null=True)

    def to_internal_value(self, data):
        if hasattr(data, "copy"):
            data = data.copy()
        else:
            data = dict(data)
        if "dueDate" in data and "due_date" not in data:
            data["due_date"] = data["dueDate"]
        return super().to_internal_value(data)

    def validate_title(self, value):
        val = value.strip()
        if not val:
            raise serializers.ValidationError("Title cannot be blank.")
        return val

    def validate(self, attrs):
        initial_data = getattr(self, "initial_data", {})
        if "project" in initial_data or "project_id" in initial_data or "projectId" in initial_data:
            raise serializers.ValidationError({
                "project": ["Changing the project of an existing issue is not allowed."]
            })

        if "resolved_at" in initial_data or "resolvedAt" in initial_data:
            raise serializers.ValidationError({
                "resolved_at": ["Controlling resolution timestamp directly is not allowed."]
            })
        if "resolved_by" in initial_data or "resolvedBy" in initial_data:
            raise serializers.ValidationError({
                "resolved_by": ["Controlling resolver directly is not allowed."]
            })

        if "title" in attrs and isinstance(attrs["title"], str):
            attrs["title"] = attrs["title"].strip()
        if "description" in attrs and isinstance(attrs["description"], str):
            attrs["description"] = attrs["description"].strip()
        if "assignee" in attrs and isinstance(attrs["assignee"], str):
            attrs["assignee"] = attrs["assignee"].strip()

        return attrs


class DailyLogSerializer(serializers.ModelSerializer):
    projectId = serializers.IntegerField(source="project_id", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)
    createdBy = serializers.SerializerMethodField()

    class Meta:
        model = DailyLog
        fields = [
            "id",
            "project",
            "projectId",
            "date",
            "workers",
            "summary",
            "created_by",
            "createdBy",
            "created_at",
            "updated_at",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields

    def get_createdBy(self, obj):
        if not obj.created_by:
            return None
        user = obj.created_by
        full_name = user.get_full_name().strip() if hasattr(user, "get_full_name") else ""
        if not full_name:
            first_name = (getattr(user, "first_name", "") or "").strip()
            last_name = (getattr(user, "last_name", "") or "").strip()
            full_name = f"{first_name} {last_name}".strip()

        if full_name:
            display_name = full_name
        elif getattr(user, "role", ""):
            display_name = user.get_role_display() if hasattr(user, "get_role_display") else user.role.capitalize()
        else:
            display_name = "Unknown user"

        return {
            "id": user.pk,
            "email": user.email,
            "name": display_name,
            "full_name": display_name,
            "fullName": display_name,
            "first_name": getattr(user, "first_name", "") or "",
            "last_name": getattr(user, "last_name", "") or "",
            "role": getattr(user, "role", "") or "",
        }


class DailyLogCreateSerializer(serializers.Serializer):
    date = serializers.DateField(required=True)
    workers = serializers.IntegerField(required=False, default=0, min_value=0)
    summary = serializers.CharField(required=True)

    def to_internal_value(self, data):
        if hasattr(data, "copy"):
            data = data.copy()
        else:
            data = dict(data)
        return super().to_internal_value(data)

    def validate_summary(self, value):
        val = value.strip()
        if not val:
            raise serializers.ValidationError("Summary cannot be blank.")
        return val

    def validate_workers(self, value):
        if value < 0:
            raise serializers.ValidationError("Workers cannot be negative.")
        return value

    def validate(self, attrs):
        initial_data = getattr(self, "initial_data", {})
        if "created_by" in initial_data or "createdBy" in initial_data:
            raise serializers.ValidationError({
                "created_by": ["Controlling creator directly is not allowed."]
            })

        attrs.pop("project", None)
        attrs.pop("project_id", None)
        attrs.pop("projectId", None)
        attrs.pop("is_deleted", None)
        attrs.pop("deleted_at", None)
        attrs.pop("deleted_by", None)
        return attrs


class DailyLogUpdateSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    workers = serializers.IntegerField(required=False, min_value=0)
    summary = serializers.CharField(required=False)

    def to_internal_value(self, data):
        if hasattr(data, "copy"):
            data = data.copy()
        else:
            data = dict(data)
        return super().to_internal_value(data)

    def validate_summary(self, value):
        val = value.strip()
        if not val:
            raise serializers.ValidationError("Summary cannot be blank.")
        return val

    def validate_workers(self, value):
        if value < 0:
            raise serializers.ValidationError("Workers cannot be negative.")
        return value

    def validate(self, attrs):
        initial_data = getattr(self, "initial_data", {})
        if "project" in initial_data or "project_id" in initial_data or "projectId" in initial_data:
            raise serializers.ValidationError({
                "project": ["Changing the project of an existing daily log is not allowed."]
            })

        if "created_by" in initial_data or "createdBy" in initial_data:
            raise serializers.ValidationError({
                "created_by": ["Controlling creator directly is not allowed."]
            })

        attrs.pop("is_deleted", None)
        attrs.pop("deleted_at", None)
        attrs.pop("deleted_by", None)
        return attrs




