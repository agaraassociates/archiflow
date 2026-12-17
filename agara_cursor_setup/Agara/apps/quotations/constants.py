class QuotationStatus:
    DRAFT = "draft"
    SENT = "sent"
    APPROVED = "approved"
    ACCEPTED = "approved"
    REJECTED = "rejected"

    CHOICES = [
        (DRAFT, "Draft"),
        (SENT, "Sent"),
        (APPROVED, "Approved"),
        (REJECTED, "Rejected"),
    ]

    DEFAULT = DRAFT


class LineItemSource:
    BOQ = "boq"
    MANUAL = "manual"

    CHOICES = [
        (BOQ, "BOQ"),
        (MANUAL, "Manual"),
    ]
