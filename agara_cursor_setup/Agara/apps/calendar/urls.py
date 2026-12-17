from django.urls import path

from apps.calendar.views import (
    CalendarEventDetailView,
    CalendarEventListCreateView,
    ProjectMilestoneDetailView,
    ProjectMilestoneListCreateView,
    UpcomingCalendarEventsView,
)

urlpatterns = [
    path("events/", CalendarEventListCreateView.as_view(), name="calendar-event-list-create"),
    path("events/<int:event_id>/", CalendarEventDetailView.as_view(), name="calendar-event-detail"),
    path("milestones/", ProjectMilestoneListCreateView.as_view(), name="project-milestone-list-create"),
    path("milestones/<int:milestone_id>/", ProjectMilestoneDetailView.as_view(), name="project-milestone-detail"),
    path("upcoming/", UpcomingCalendarEventsView.as_view(), name="calendar-upcoming-events"),
]
