class DesignType:
    FLOOR_PLAN = "floor_plan"
    THREE_D_RENDER = "3d_render"
    MOOD_BOARD = "mood_board"
    CAD = "cad"
    OTHER = "other"
    CONCEPT_DESIGN = "concept_design"
    FURNITURE_LAYOUT = "furniture_layout"
    ELECTRICAL_LAYOUT = "electrical_layout"
    PLUMBING_LAYOUT = "plumbing_layout"
    CEILING_LAYOUT = "ceiling_layout"
    ELEVATION = "elevation"
    SECTION = "section"
    WORKING_DRAWING = "working_drawing"
    STRUCTURAL_DRAWING = "structural_drawing"
    APPROVAL_DRAWING = "approval_drawing"
    WALKTHROUGH_VIDEO = "walkthrough_video"

    CHOICES = [
        (FLOOR_PLAN, "Floor Plan"),
        (THREE_D_RENDER, "3D Render"),
        (MOOD_BOARD, "Mood Board"),
        (CAD, "CAD"),
        (OTHER, "Other"),
        (CONCEPT_DESIGN, "Concept Design"),
        (FURNITURE_LAYOUT, "Furniture Layout"),
        (ELECTRICAL_LAYOUT, "Electrical Layout"),
        (PLUMBING_LAYOUT, "Plumbing Layout"),
        (CEILING_LAYOUT, "Ceiling Layout"),
        (ELEVATION, "Elevation"),
        (SECTION, "Section"),
        (WORKING_DRAWING, "Working Drawing"),
        (STRUCTURAL_DRAWING, "Structural Drawing"),
        (APPROVAL_DRAWING, "Approval Drawing"),
        (WALKTHROUGH_VIDEO, "Walkthrough Video"),
    ]


class DesignStatus:
    DRAFT = "draft"
    UNDER_REVIEW = "under_review"
    REVIEWED = "reviewed"
    APPROVED = "approved"
    PENDING_CLIENT = "pending_client"
    REVISION_REQUIRED = "revision_required"
    REVIEW = "review"

    CHOICES = [
        (DRAFT, "Draft"),
        (UNDER_REVIEW, "Under Review"),
        (REVIEWED, "Reviewed"),
        (APPROVED, "Approved"),
        (PENDING_CLIENT, "Pending Client"),
        (REVISION_REQUIRED, "Revision Required"),
        (REVIEW, "Review"),
    ]

    DEFAULT = DRAFT
