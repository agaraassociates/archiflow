"""
ReportLab PDF generation helpers.

ReportLab generates bytes; Cloudinary stores files; SQLite stores metadata.
"""
from io import BytesIO

from integrations.reportlab.config import is_reportlab_enabled


class QuotationPdfError(Exception):
    def __init__(self, message="Quotation PDF generation failed."):
        self.message = message
        super().__init__(self.message)


class ReportPdfError(Exception):
    def __init__(self, message="Report PDF generation failed."):
        self.message = message
        super().__init__(self.message)


def generate_report_pdf(*, report_type, report_data):
    """Generate a PDF bytes buffer for a predefined report."""
    if not is_reportlab_enabled():
        raise ReportPdfError("ReportLab integration is not enabled.")

    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import mm
        from reportlab.pdfgen import canvas
    except ImportError as exc:
        raise ReportPdfError("ReportLab is not installed.") from exc

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    _, height = A4
    y = height - 20 * mm

    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(20 * mm, y, f"Agara Architect Report: {report_type.replace('-', ' ').title()}")
    y -= 12 * mm

    pdf.setFont("Helvetica", 10)
    summary = report_data.get("summary", {})
    for key, value in summary.items():
        if y < 25 * mm:
            pdf.showPage()
            y = height - 20 * mm
            pdf.setFont("Helvetica", 10)
        if isinstance(value, dict):
            pdf.setFont("Helvetica-Bold", 10)
            pdf.drawString(20 * mm, y, f"{key.replace('_', ' ').title()}:")
            y -= 6 * mm
            pdf.setFont("Helvetica", 10)
            for sub_key, sub_value in value.items():
                pdf.drawString(25 * mm, y, f"{sub_key}: {sub_value}")
                y -= 5 * mm
        else:
            pdf.drawString(20 * mm, y, f"{key.replace('_', ' ').title()}: {value}")
            y -= 6 * mm

    pdf.showPage()
    pdf.save()
    buffer.seek(0)
    return buffer


def generate_quotation_pdf(*, quotation, version, line_items):
    """Generate a PDF bytes buffer for a frozen quotation version."""
    if not is_reportlab_enabled():
        raise QuotationPdfError("ReportLab integration is not enabled.")

    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import mm
        from reportlab.pdfgen import canvas
    except ImportError as exc:
        raise QuotationPdfError("ReportLab is not installed.") from exc

    client_name = ""
    project_name = "N/A"
    try:
        project = getattr(quotation, "project", None)
        if project is not None:
            raw_proj_name = getattr(project, "name", None)
            if isinstance(raw_proj_name, str) and raw_proj_name.strip():
                project_name = raw_proj_name.strip()
            client = getattr(project, "client", None)
            if client is not None:
                raw_client_name = getattr(client, "name", None)
                if isinstance(raw_client_name, str) and raw_client_name.strip():
                    client_name = raw_client_name.strip()
                else:
                    raw_company = getattr(client, "company", None)
                    if isinstance(raw_company, str) and raw_company.strip():
                        client_name = raw_company.strip()
    except Exception:
        pass

    client_display = client_name if client_name else "N/A"
    raw_title = getattr(quotation, "title", None)
    title_display = raw_title.strip() if isinstance(raw_title, str) else (str(raw_title) if raw_title is not None else "")
    raw_version = getattr(version, "version_number", None)
    version_display = str(raw_version) if raw_version is not None else ""
    is_superseded = getattr(version, "is_superseded", False) is True
    if is_superseded:
        status_display = "Superseded"
    else:
        status_display = (
            quotation.get_status_display()
            if hasattr(quotation, "get_status_display") and callable(quotation.get_status_display)
            else str(getattr(quotation, "status", ""))
        )

    page_width, page_height = A4
    margin_top = 20 * mm
    margin_bottom = 20 * mm
    margin_left = 20 * mm
    margin_right = 20 * mm

    content_left = margin_left
    content_right = page_width - margin_right
    content_width = content_right - content_left
    content_bottom = margin_bottom

    # Calculate table column positions dynamically from available content width
    col_desc_x = content_left
    col_qty_right = content_left + content_width * 0.58
    col_unit_x = content_left + content_width * 0.61
    col_rate_right = content_left + content_width * 0.79
    col_amount_right = content_right

    def _fit_text(text, font_name, font_size, max_w):
        try:
            from reportlab.pdfbase import pdfmetrics
            if pdfmetrics.stringWidth(text, font_name, font_size) <= max_w:
                return text
            while len(text) > 3 and pdfmetrics.stringWidth(text + "...", font_name, font_size) > max_w:
                text = text[:-1]
            return text + "..."
        except Exception:
            return text[:80]

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    y = page_height - margin_top

    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(content_left, y, "Agara Architect Quotation")
    y -= 10 * mm

    pdf.setFont("Helvetica", 10)
    pdf.drawString(content_left, y, _fit_text(f"Title: {title_display}", "Helvetica", 10, content_width))
    y -= 6 * mm
    pdf.drawString(content_left, y, _fit_text(f"Project: {project_name}", "Helvetica", 10, content_width))
    y -= 6 * mm
    pdf.drawString(content_left, y, _fit_text(f"Client Name: {client_display}", "Helvetica", 10, content_width))
    y -= 6 * mm
    pdf.drawString(content_left, y, _fit_text(f"Version: {version_display}", "Helvetica", 10, content_width))
    y -= 6 * mm
    pdf.drawString(content_left, y, _fit_text(f"Status: {status_display}", "Helvetica", 10, content_width))
    y -= 10 * mm

    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(col_desc_x, y, "Description")
    pdf.drawRightString(col_qty_right, y, "Qty")
    pdf.drawString(col_unit_x, y, "Unit")
    pdf.drawRightString(col_rate_right, y, "Rate")
    pdf.drawRightString(col_amount_right, y, "Amount")
    y -= 6 * mm
    pdf.setFont("Helvetica", 9)

    max_desc_w = (col_qty_right - col_desc_x) - 10 * mm
    for item in line_items:
        if y - 5 * mm < content_bottom:
            pdf.showPage()
            y = page_height - margin_top
            pdf.setFont("Helvetica", 9)
        desc = _fit_text(str(item.description), "Helvetica", 9, max_desc_w)
        pdf.drawString(col_desc_x, y, desc)
        pdf.drawRightString(col_qty_right, y, str(item.quantity))
        pdf.drawString(col_unit_x, y, str(item.unit)[:8])
        pdf.drawRightString(col_rate_right, y, str(item.rate))
        pdf.drawRightString(col_amount_right, y, str(item.amount))
        y -= 5 * mm

    y -= 8 * mm
    if y - 24 * mm < content_bottom:
        pdf.showPage()
        y = page_height - margin_top

    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawRightString(content_right, y, f"Subtotal: {getattr(version, 'subtotal', '0.00')}")
    y -= 6 * mm
    pdf.drawRightString(content_right, y, f"Discount: {getattr(version, 'discount', '0.00')}")
    y -= 6 * mm
    pdf.drawRightString(content_right, y, f"Tax: {getattr(version, 'tax_amount', '0.00')}")
    y -= 6 * mm
    pdf.drawRightString(content_right, y, f"Grand Total: {getattr(version, 'grand_total', '0.00')}")

    pdf.showPage()
    pdf.save()
    buffer.seek(0)
    return buffer
