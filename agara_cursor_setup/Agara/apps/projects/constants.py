class ProjectStatus:
    PLANNING = "planning"
    IN_PROGRESS = "in_progress"
    ON_HOLD = "on_hold"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

    CHOICES = [
        (PLANNING, "Planning"),
        (IN_PROGRESS, "In Progress"),
        (ON_HOLD, "On Hold"),
        (COMPLETED, "Completed"),
        (CANCELLED, "Cancelled"),
    ]


ACTIVE_PROJECT_STATUSES = (
    ProjectStatus.PLANNING,
    ProjectStatus.IN_PROGRESS,
)


class InvoiceStatus:
    """Persisted invoice payment states. Overdue is derived at read time."""

    PENDING = "pending"
    PAID = "paid"
    CANCELLED = "cancelled"

    CHOICES = [
        (PENDING, "Pending"),
        (PAID, "Paid"),
        (CANCELLED, "Cancelled"),
    ]


class QueryStatus:
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"

    CHOICES = [
        (OPEN, "Open"),
        (IN_PROGRESS, "In Progress"),
        (RESOLVED, "Resolved"),
        (CLOSED, "Closed"),
    ]


VALID_QUERY_STATUS_TRANSITIONS = {
    QueryStatus.OPEN: {QueryStatus.IN_PROGRESS, QueryStatus.RESOLVED, QueryStatus.CLOSED},
    QueryStatus.IN_PROGRESS: {QueryStatus.OPEN, QueryStatus.RESOLVED, QueryStatus.CLOSED},
    QueryStatus.RESOLVED: {QueryStatus.OPEN, QueryStatus.IN_PROGRESS, QueryStatus.CLOSED},
    QueryStatus.CLOSED: {QueryStatus.OPEN, QueryStatus.IN_PROGRESS},
}


class CommentVisibility:
    CLIENT_VISIBLE = "client_visible"
    INTERNAL = "internal"

    CHOICES = [
        (CLIENT_VISIBLE, "Client Visible"),
        (INTERNAL, "Internal"),
    ]


class TaskColumn:
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    INSPECTION = "inspection"
    DONE = "done"

    CHOICES = [
        (TODO, "To Do"),
        (IN_PROGRESS, "In Progress"),
        (INSPECTION, "Inspection"),
        (DONE, "Done"),
    ]


class TaskPriority:
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

    CHOICES = [
        (LOW, "Low"),
        (MEDIUM, "Medium"),
        (HIGH, "High"),
    ]


class IssuePriority:
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

    CHOICES = [
        (LOW, "Low"),
        (MEDIUM, "Medium"),
        (HIGH, "High"),
    ]


class IssueStatus:
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"

    CHOICES = [
        (OPEN, "Open"),
        (IN_PROGRESS, "In Progress"),
        (RESOLVED, "Resolved"),
    ]


