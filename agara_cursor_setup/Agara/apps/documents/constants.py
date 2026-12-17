class DocumentType:
    AGREEMENT = "agreement"
    CONTRACT = "contract"
    GENERAL = "general"
    OTHER = "other"
    REPORT = "report"
    SPECIFICATION = "specification"
    DRAWING = "drawing"
    INVOICE = "invoice"
    SITE_PHOTO = "site_photo"

    CHOICES = [
        (AGREEMENT, "Agreement"),
        (CONTRACT, "Contract"),
        (GENERAL, "General"),
        (OTHER, "Other"),
        (REPORT, "Report"),
        (SPECIFICATION, "Specification"),
        (DRAWING, "Drawing"),
        (INVOICE, "Invoice"),
        (SITE_PHOTO, "Site Photo"),
    ]


class DocumentStatus:
    ACTIVE = "active"
    ARCHIVED = "archived"

    CHOICES = [
        (ACTIVE, "Active"),
        (ARCHIVED, "Archived"),
    ]

    DEFAULT = ACTIVE


class DeliveryType:
    UPLOAD = "upload"
    AUTHENTICATED = "authenticated"

    CHOICES = [
        (UPLOAD, "Upload (Public)"),
        (AUTHENTICATED, "Authenticated"),
    ]

