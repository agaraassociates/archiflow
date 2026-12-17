from apps.designs.constants import DesignStatus, DesignType
from apps.documents.constants import DocumentType
from apps.projects.constants import ProjectStatus
from apps.quotations.constants import QuotationStatus

PROJECT_STATUS_MAP = {
    "concept": ProjectStatus.PLANNING,
    "design_dev": ProjectStatus.PLANNING,
    "execution": ProjectStatus.IN_PROGRESS,
    "handover": ProjectStatus.ON_HOLD,
    "completed": ProjectStatus.COMPLETED,
}

MILESTONE_STATUS_MAP = {
    "completed": "completed",
    "in_progress": "in_progress",
    "upcoming": "upcoming",
    "delayed": "delayed",
}

INVOICE_STATUS_MAP = {
    "paid": "paid",
    "pending": "pending",
    "overdue": "pending",
    "cancelled": "cancelled",
}

QUOTATION_STATUS_MAP = {
    "draft": QuotationStatus.DRAFT,
    "sent": QuotationStatus.SENT,
    "approved": QuotationStatus.APPROVED,
    "accepted": QuotationStatus.APPROVED,
    "rejected": QuotationStatus.REJECTED,
}

DESIGN_STATUS_MAP = {
    "draft": DesignStatus.DRAFT,
    "review": DesignStatus.UNDER_REVIEW,
    "pending_client": DesignStatus.UNDER_REVIEW,
    "approved": DesignStatus.REVIEWED,
}

DESIGN_TYPE_MAP = {
    "floor_plan": DesignType.FLOOR_PLAN,
    "3d_render": DesignType.THREE_D_RENDER,
    "mood_board": DesignType.MOOD_BOARD,
    "cad": DesignType.CAD,
}

DOCUMENT_TYPE_MAP = {
    "contract": DocumentType.CONTRACT,
    "agreement": DocumentType.CONTRACT,
    "report": DocumentType.REPORT,
    "specification": DocumentType.GENERAL,
    "drawing": DocumentType.OTHER,
    "invoice": DocumentType.OTHER,
}

SEED_MARKER_CLIENT_NAME = "Rajesh & Priya Mehta"
