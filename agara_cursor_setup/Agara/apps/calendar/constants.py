class CalendarEventType:
    SITE_VISIT = "site_visit"
    MILESTONE = "milestone"
    CLIENT_MEETING = "client_meeting"

    CHOICES = [
        (SITE_VISIT, "Site Visit"),
        (MILESTONE, "Milestone"),
        (CLIENT_MEETING, "Client Meeting"),
    ]


class MilestoneStatus:
    UPCOMING = "upcoming"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    DELAYED = "delayed"

    CHOICES = [
        (UPCOMING, "Upcoming"),
        (IN_PROGRESS, "In Progress"),
        (COMPLETED, "Completed"),
        (DELAYED, "Delayed"),
    ]

    DEFAULT = UPCOMING
