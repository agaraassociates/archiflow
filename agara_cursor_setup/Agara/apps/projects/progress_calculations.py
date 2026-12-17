from apps.calendar.constants import MilestoneStatus
from apps.calendar.models import ProjectMilestone


def get_project_milestone_summary(project_id):
    """Return milestone counts grouped by status for a project."""
    milestones = ProjectMilestone.objects.filter(project_id=project_id)
    return {
        "total": milestones.count(),
        "upcoming": milestones.filter(status=MilestoneStatus.UPCOMING).count(),
        "in_progress": milestones.filter(status=MilestoneStatus.IN_PROGRESS).count(),
        "completed": milestones.filter(status=MilestoneStatus.COMPLETED).count(),
        "delayed": milestones.filter(status=MilestoneStatus.DELAYED).count(),
    }
