from rest_framework import serializers


class MilestoneSummarySerializer(serializers.Serializer):
    total = serializers.IntegerField()
    upcoming = serializers.IntegerField()
    in_progress = serializers.IntegerField()
    completed = serializers.IntegerField()
    delayed = serializers.IntegerField()


class ProjectSummaryProjectSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    client_id = serializers.IntegerField()
    client_name = serializers.CharField()
    status = serializers.CharField()
    is_active = serializers.BooleanField()
    progress_percent = serializers.IntegerField(allow_null=True)
    milestone_summary = MilestoneSummarySerializer()


class ProjectSummaryTotalsSerializer(serializers.Serializer):
    total_projects = serializers.IntegerField()
    active_projects = serializers.IntegerField()
    completed_projects = serializers.IntegerField()
    on_hold_projects = serializers.IntegerField()
    cancelled_projects = serializers.IntegerField()
    by_status = serializers.DictField(child=serializers.IntegerField())
    quotation_status_counts = serializers.DictField(child=serializers.IntegerField())


class ProjectSummaryReportSerializer(serializers.Serializer):
    summary = ProjectSummaryTotalsSerializer()
    projects = ProjectSummaryProjectSerializer(many=True)


class BoqCategoryReportSerializer(serializers.Serializer):
    categoryId = serializers.IntegerField(source="category_id")
    categoryName = serializers.CharField(source="category_name")
    floorAreaName = serializers.CharField(source="floor_area_name")
    total = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)


class BoqProjectReportSerializer(serializers.Serializer):
    projectId = serializers.IntegerField(source="project_id")
    projectName = serializers.CharField(source="project_name")
    clientId = serializers.IntegerField(source="client_id")
    clientName = serializers.CharField(source="client_name")
    boqTotal = serializers.DecimalField(max_digits=14, decimal_places=2, source="boq_total", required=False)
    itemCount = serializers.IntegerField(source="item_count")
    categories = BoqCategoryReportSerializer(many=True)


class BoqSummaryTotalsSerializer(serializers.Serializer):
    totalBoqValue = serializers.DecimalField(max_digits=14, decimal_places=2, source="total_boq_value", required=False)
    projectCount = serializers.IntegerField(source="project_count")
    itemCount = serializers.IntegerField(source="item_count")


class BoqSummaryReportSerializer(serializers.Serializer):
    summary = BoqSummaryTotalsSerializer()
    projects = BoqProjectReportSerializer(many=True)


class FinanceProjectReportSerializer(serializers.Serializer):
    project_id = serializers.IntegerField()
    project_name = serializers.CharField()
    client_id = serializers.IntegerField()
    client_name = serializers.CharField()
    invoice_total = serializers.DecimalField(max_digits=14, decimal_places=2)
    expense_total = serializers.DecimalField(max_digits=14, decimal_places=2)
    payment_total = serializers.DecimalField(max_digits=14, decimal_places=2)
    paid_amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    outstanding_amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    pending_invoice_total = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    overdue_invoice_count = serializers.IntegerField()
    overdue_invoice_amount = serializers.DecimalField(max_digits=14, decimal_places=2)


class FinanceSummaryTotalsSerializer(serializers.Serializer):
    invoice_total = serializers.DecimalField(max_digits=14, decimal_places=2)
    expense_total = serializers.DecimalField(max_digits=14, decimal_places=2)
    payment_total = serializers.DecimalField(max_digits=14, decimal_places=2)
    paid_amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    outstanding_amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    overdue_invoice_count = serializers.IntegerField()
    overdue_invoice_amount = serializers.DecimalField(max_digits=14, decimal_places=2)


class FinancialSummaryReportSerializer(serializers.Serializer):
    summary = FinanceSummaryTotalsSerializer()
    projects = FinanceProjectReportSerializer(many=True)


class ClientPortfolioClientSerializer(serializers.Serializer):
    client_id = serializers.IntegerField()
    client_name = serializers.CharField()
    project_count = serializers.IntegerField()
    active_project_count = serializers.IntegerField()
    milestone_total = serializers.IntegerField()
    milestone_completed = serializers.IntegerField()
    invoice_total = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    expense_total = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    payment_total = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    paid_amount = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    outstanding_amount = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    overdue_invoice_count = serializers.IntegerField(required=False)
    overdue_invoice_amount = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)


class ClientPortfolioTotalsSerializer(serializers.Serializer):
    total_clients = serializers.IntegerField()
    total_projects = serializers.IntegerField()


class ClientPortfolioReportSerializer(serializers.Serializer):
    summary = ClientPortfolioTotalsSerializer()
    clients = ClientPortfolioClientSerializer(many=True)


class ReportGeneratePdfSerializer(serializers.Serializer):
    client_id = serializers.IntegerField()
    project_id = serializers.IntegerField(required=False, allow_null=True)
    status = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    date_from = serializers.DateField(required=False, allow_null=True)
    date_to = serializers.DateField(required=False, allow_null=True)


class ReportPdfResultSerializer(serializers.Serializer):
    report_type = serializers.CharField()
    report = serializers.DictField()
    document_id = serializers.IntegerField()
    document_name = serializers.CharField()
    secure_url = serializers.URLField()
    cloudinary_public_id = serializers.CharField()


class BusinessAlertProjectSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    clientId = serializers.IntegerField(source="client_id")
    clientName = serializers.CharField(source="client_name")


class BusinessAlertSerializer(serializers.Serializer):
    id = serializers.CharField()
    type = serializers.CharField()
    title = serializers.CharField()
    description = serializers.CharField()
    project = BusinessAlertProjectSerializer()
    severity = serializers.CharField()
    dueAt = serializers.DateTimeField(source="due_at")
    sourceType = serializers.CharField(source="source_type")
    sourceId = serializers.CharField(source="source_id")
    href = serializers.CharField()


class DashboardKpiSerializer(serializers.Serializer):
    activeProjects = serializers.IntegerField(source="active_projects")
    pendingApprovals = serializers.IntegerField(source="pending_approvals")
    revenue = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    executionPercent = serializers.IntegerField(source="execution_percent")
    approvalsPercent = serializers.IntegerField(source="approvals_percent")


class ApprovalQueueItemSerializer(serializers.Serializer):
    id = serializers.CharField()
    title = serializers.CharField()
    description = serializers.CharField()
    projectName = serializers.CharField(source="project_name")
    priority = serializers.CharField()
    actionLabel = serializers.CharField(source="action_label")
    href = serializers.CharField()


class DashboardSerializer(serializers.Serializer):
    totalClients = serializers.IntegerField(source="total_clients")
    totalProjects = serializers.IntegerField(source="total_projects")
    activeProjects = serializers.IntegerField(source="active_projects")
    completedProjects = serializers.IntegerField(source="completed_projects")
    activeBoqValue = serializers.DecimalField(max_digits=14, decimal_places=2, source="active_boq_value", required=False)
    kpis = DashboardKpiSerializer()
    approvalQueue = ApprovalQueueItemSerializer(many=True, source="approval_queue")
    upcomingEvents = serializers.SerializerMethodField()
    businessAlerts = BusinessAlertSerializer(many=True, source="business_alerts")

    def get_upcomingEvents(self, obj):
        from apps.calendar.serializers import CalendarEventSerializer

        return CalendarEventSerializer(obj["upcoming_events"], many=True).data

    def get_upcoming_events(self, obj):
        return self.get_upcomingEvents(obj)


class ClientDashboardSerializer(serializers.Serializer):
    """
    Client-safe dashboard serializer.
    Returns metrics strictly scoped to the authenticated Client.
    Never exposes company revenue, internal expenses, profit, or other clients' data.
    """
    totalProjects = serializers.IntegerField(source="total_projects")
    activeProjects = serializers.IntegerField(source="active_projects")
    completedProjects = serializers.IntegerField(source="completed_projects")
    pendingInvoiceCount = serializers.IntegerField(source="pending_invoice_count")
    outstandingInvoiceBalance = serializers.DecimalField(
        source="outstanding_invoice_balance", max_digits=14, decimal_places=2
    )
    activeBoqValue = serializers.DecimalField(
        max_digits=14, decimal_places=2, source="active_boq_value", required=False
    )
    kpis = DashboardKpiSerializer()
    approvalQueue = ApprovalQueueItemSerializer(many=True, source="approval_queue")
    upcomingEvents = serializers.SerializerMethodField()
    businessAlerts = BusinessAlertSerializer(many=True, source="business_alerts")

    def get_upcomingEvents(self, obj):
        from apps.calendar.serializers import CalendarEventSerializer

        return CalendarEventSerializer(obj["upcoming_events"], many=True).data

    def get_upcoming_events(self, obj):
        return self.get_upcomingEvents(obj)
