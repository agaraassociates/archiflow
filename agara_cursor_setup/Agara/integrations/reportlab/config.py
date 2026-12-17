"""
ReportLab configuration placeholder.

PDF generation is implemented in a later step.
ReportLab generates bytes; Cloudinary stores files; SQLite stores metadata.
"""
from django.conf import settings


def is_reportlab_enabled():
    """Return whether ReportLab integration is enabled."""
    return getattr(settings, "REPORTLAB_ENABLED", False)
