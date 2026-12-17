from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.clients.models import Client
from apps.core.models import SoftDeleteModel, TimeStampedModel
from apps.projects.constants import (
    ACTIVE_PROJECT_STATUSES,
    CommentVisibility,
    InvoiceStatus,
    IssuePriority,
    IssueStatus,
    ProjectStatus,
    QueryStatus,
    TaskColumn,
    TaskPriority,
)


class ActiveProjectManager(models.Manager):
    """Return only non-deleted projects for normal business queries."""

    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class Project(TimeStampedModel, SoftDeleteModel):
    """
    Project belonging to a Client.

    Financial totals and site milestones are handled in later steps.
    """

    client = models.ForeignKey(
        Client,
        on_delete=models.PROTECT,
        related_name="projects",
    )
    name = models.CharField(max_length=255)
    type = models.CharField(max_length=64, blank=True, default="")
    status = models.CharField(
        max_length=32,
        choices=ProjectStatus.CHOICES,
        default=ProjectStatus.PLANNING,
    )
    progress_percent = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    construction_metadata = models.JSONField(null=True, blank=True)

    objects = ActiveProjectManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["client", "status"]),
            models.Index(fields=["status"]),
            models.Index(fields=["is_deleted"]),
        ]

    def __str__(self):
        return self.name

    @property
    def is_active(self):
        return self.status in ACTIVE_PROJECT_STATUSES


class ActiveFinanceRecordManager(models.Manager):
    """Return only non-deleted finance records for normal business queries."""

    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class Invoice(TimeStampedModel, SoftDeleteModel):
    """Project invoice for client billing."""

    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    invoice_number = models.CharField(max_length=64, blank=True, default="")
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    issued_date = models.DateField()
    due_date = models.DateField()
    status = models.CharField(
        max_length=16,
        choices=InvoiceStatus.CHOICES,
        default=InvoiceStatus.PENDING,
    )
    notes = models.TextField(blank=True, default="")

    objects = ActiveFinanceRecordManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["-issued_date", "-id"]
        indexes = [
            models.Index(fields=["project", "status"]),
            models.Index(fields=["due_date"]),
            models.Index(fields=["is_deleted"]),
        ]

    def __str__(self):
        label = self.invoice_number or f"Invoice #{self.pk}"
        return f"{label} ({self.project.name})"


class Expense(TimeStampedModel, SoftDeleteModel):
    """Project expense with free-text category."""

    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="expenses",
    )
    category = models.CharField(max_length=128, blank=True, default="")
    description = models.CharField(max_length=255)
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    expense_date = models.DateField()
    notes = models.TextField(blank=True, default="")

    objects = ActiveFinanceRecordManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["-expense_date", "-id"]
        indexes = [
            models.Index(fields=["project", "category"]),
            models.Index(fields=["expense_date"]),
            models.Index(fields=["is_deleted"]),
        ]

    def __str__(self):
        return f"{self.description} ({self.project.name})"


class Payment(TimeStampedModel, SoftDeleteModel):
    """Project payment. Invoice link is optional."""

    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="payments",
    )
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    payment_date = models.DateField()
    reference = models.CharField(max_length=128, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    objects = ActiveFinanceRecordManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["-payment_date", "-id"]
        indexes = [
            models.Index(fields=["project", "payment_date"]),
            models.Index(fields=["invoice"]),
            models.Index(fields=["is_deleted"]),
        ]

    def __str__(self):
        return f"Payment {self.amount} ({self.project.name})"


class ActiveQueryManager(models.Manager):
    """Return only non-deleted queries for normal business operations."""

    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class ClientQuery(TimeStampedModel, SoftDeleteModel):
    """
    Client query / question regarding a specific project.
    Created by either the client or authorized studio staff.
    """

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="queries",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="client_queries",
    )
    subject = models.CharField(max_length=255)
    description = models.TextField()
    status = models.CharField(
        max_length=32,
        choices=QueryStatus.CHOICES,
        default=QueryStatus.OPEN,
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    objects = ActiveQueryManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["project", "status"]),
            models.Index(fields=["status"]),
            models.Index(fields=["is_deleted"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"[{self.status.upper()}] {self.subject} ({self.project.name})"


class ActiveCommentManager(models.Manager):
    """Return only non-deleted comments for normal business operations."""

    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class ClientQueryComment(TimeStampedModel, SoftDeleteModel):
    """
    Comment on a ClientQuery.
    Supports CLIENT_VISIBLE (visible to client and staff)
    and INTERNAL (visible only to staff).
    """

    query = models.ForeignKey(
        ClientQuery,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="query_comments",
    )
    content = models.TextField()
    visibility = models.CharField(
        max_length=32,
        choices=CommentVisibility.CHOICES,
        default=CommentVisibility.CLIENT_VISIBLE,
    )

    objects = ActiveCommentManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["query", "visibility"]),
            models.Index(fields=["query", "created_at"]),
            models.Index(fields=["is_deleted"]),
        ]

    def __str__(self):
        return f"Comment by {self.author} on Query #{self.query_id} ({self.visibility})"


class ActiveProjectTaskManager(models.Manager):
    """Return only non-deleted tasks for standard queries."""

    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class ProjectTask(TimeStampedModel, SoftDeleteModel):
    """
    Operational Kanban task for site progress tracking.
    Completely decoupled from contractual milestones and project.progress_percent.
    """

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    column = models.CharField(
        max_length=32,
        choices=TaskColumn.CHOICES,
        default=TaskColumn.TODO,
    )
    priority = models.CharField(
        max_length=16,
        choices=TaskPriority.CHOICES,
        default=TaskPriority.MEDIUM,
    )
    assignee = models.CharField(max_length=255, blank=True, default="")
    due_date = models.DateField(null=True, blank=True)
    order = models.PositiveIntegerField(default=0)

    objects = ActiveProjectTaskManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["order", "id"]
        indexes = [
            models.Index(fields=["project", "column", "is_deleted"]),
            models.Index(fields=["project", "is_deleted"]),
        ]

    def __str__(self):
        return f"[{self.get_column_display()}] {self.title} ({self.project.name})"


class ActiveSiteIssueManager(models.Manager):
    """Return only non-deleted site issues for standard queries."""

    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class SiteIssue(TimeStampedModel, SoftDeleteModel):
    """
    Operational site issue for tracking defects, observations, and snags.
    Completely decoupled from contractual milestones and project.progress_percent.
    """

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="site_issues",
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    priority = models.CharField(
        max_length=20,
        choices=IssuePriority.CHOICES,
        default=IssuePriority.MEDIUM,
    )
    status = models.CharField(
        max_length=20,
        choices=IssueStatus.CHOICES,
        default=IssueStatus.OPEN,
    )
    assignee = models.CharField(max_length=255, blank=True, default="")
    due_date = models.DateField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_site_issues",
    )

    objects = ActiveSiteIssueManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["project", "status", "is_deleted"]),
            models.Index(fields=["project", "priority", "is_deleted"]),
        ]

    def __str__(self):
        return f"[{self.get_status_display()}] {self.title} ({self.project.name})"


class ActiveDailyLogManager(models.Manager):
    """Return only non-deleted daily logs for standard queries."""

    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class DailyLog(TimeStampedModel, SoftDeleteModel):
    """
    Operational daily log for site progress tracking.
    Records daily work summaries, date, worker headcount, and staff author.
    Completely decoupled from contractual milestones and project.progress_percent.
    """

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="daily_logs",
    )
    date = models.DateField()
    workers = models.PositiveIntegerField(default=0)
    summary = models.TextField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_daily_logs",
    )

    objects = ActiveDailyLogManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["-date", "-created_at", "-id"]
        indexes = [
            models.Index(fields=["project", "date", "is_deleted"]),
            models.Index(fields=["project", "is_deleted"]),
        ]

    def __str__(self):
        return f"Daily Log {self.date} ({self.project.name})"




