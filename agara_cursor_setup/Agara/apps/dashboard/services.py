from django.db import transaction
from django.utils import timezone

from apps.audit.services import get_client_ip, log_create
from apps.clients.models import Client
from apps.dashboard.constants import ReportType
from apps.dashboard.selectors import get_report_data
from apps.documents.constants import DeliveryType, DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.documents.services import (
    ClientProjectMismatchError,
    InvalidClientError,
    InvalidProjectError,
    _compensate_uploaded_asset,
    _validate_client_project,
)
from apps.projects.models import Project
from integrations.cloudinary.service import (
    CloudinaryNotConfiguredError,
    CloudinaryUploadError,
    delete_file,
    upload_pdf_buffer,
)
from integrations.reportlab.service import ReportPdfError, generate_report_pdf


class InvalidReportTypeError(Exception):
    def __init__(self, message="Invalid report type."):
        self.message = message
        super().__init__(self.message)


class ReportPdfUploadError(Exception):
    def __init__(self, message="Report PDF upload failed."):
        self.message = message
        super().__init__(self.message)


def _require_active_client(client):
    if client is None or client.is_deleted:
        raise InvalidClientError()


def _require_active_project(project):
    if project is None or project.is_deleted:
        raise InvalidProjectError()


def _report_cloudinary_folder(*, client, project=None):
    if project is not None:
        return f"reports/client_{client.pk}/project_{project.pk}"
    return f"reports/client_{client.pk}"


def _report_display_name(report_type):
    for value, label in ReportType.CHOICES:
        if value == report_type:
            return label
    return report_type.replace("-", " ").title()


def generate_report_pdf_document(
    *,
    user,
    report_type,
    client_id,
    project_id=None,
    status=None,
    date_from=None,
    date_to=None,
    request=None,
):
    from apps.core.permissions import enforce_permission

    enforce_permission(user, "reports.export", request=request, entity_type="Report", entity_id=report_type or "export")

    if report_type not in ReportType.ALL:
        raise InvalidReportTypeError()

    if report_type == ReportType.FINANCIAL_SUMMARY:
        enforce_permission(user, "finance.view", request=request, entity_type="Report", entity_id=report_type)

    try:
        client = Client.objects.get(pk=client_id, is_deleted=False)
    except Client.DoesNotExist as exc:
        raise InvalidClientError() from exc

    project = None
    if project_id is not None:
        try:
            project = Project.objects.select_related("client").get(pk=project_id, is_deleted=False)
        except Project.DoesNotExist as exc:
            raise InvalidProjectError() from exc

    _require_active_client(client)
    if project is not None:
        _require_active_project(project)
    _validate_client_project(client, project)

    report_data = get_report_data(
        report_type,
        client_id=client_id,
        project_id=project_id,
        status=status,
        date_from=date_from,
        date_to=date_to,
        user=user,
    )
    if report_data is None:
        raise InvalidReportTypeError()

    try:
        pdf_buffer = generate_report_pdf(report_type=report_type, report_data=report_data)
        filename = f"report-{report_type}-client-{client.pk}.pdf"
        if project is not None:
            filename = f"report-{report_type}-project-{project.pk}.pdf"
        upload_result = upload_pdf_buffer(
            buffer=pdf_buffer,
            filename=filename,
            folder=_report_cloudinary_folder(client=client, project=project),
        )
    except (ReportPdfError, CloudinaryNotConfiguredError, CloudinaryUploadError) as exc:
        raise ReportPdfUploadError(getattr(exc, "message", str(exc))) from exc

    try:
        with transaction.atomic():
            document = Document.objects.create(
                client=client,
                project=project,
                name=f"{_report_display_name(report_type)} Report",
                document_type=DocumentType.REPORT,
                status=DocumentStatus.DEFAULT,
                uploaded_by=user,
                uploaded_at=timezone.now(),
                **upload_result,
            )
            log_create(
                user=user,
                entity_type="Document",
                entity_id=document.pk,
                new_value={
                    "id": document.pk,
                    "client_id": document.client_id,
                    "project_id": document.project_id,
                    "name": document.name,
                    "document_type": document.document_type,
                    "report_type": report_type,
                },
                ip_address=get_client_ip(request),
            )
            log_create(
                user=user,
                entity_type="Report",
                entity_id=report_type,
                new_value={
                    "report_type": report_type,
                    "client_id": client.pk,
                    "project_id": project.pk if project else None,
                    "document_id": document.pk,
                },
                ip_address=get_client_ip(request),
            )
    except Exception:
        _compensate_uploaded_asset(
            metadata=upload_result,
            context="generate_report_pdf_document",
            delete_fn=delete_file,
            default_delivery_type=DeliveryType.UPLOAD,
        )
        raise

    return {
        "report_type": report_type,
        "report": report_data,
        "document_id": document.pk,
        "document_name": document.name,
        "secure_url": document.secure_url,
        "cloudinary_public_id": document.cloudinary_public_id,
    }
