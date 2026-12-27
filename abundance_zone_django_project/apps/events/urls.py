from django.urls import path

from .views import (
    EventAttendanceView,
    EventCalendarView,
    EventCancelView,
    EventCreateView,
    EventDetailView,
    EventListView,
    RSVPView,
    EventUpdateView,
)

app_name = "events"

urlpatterns = [
    path("", EventListView.as_view(), name="list"),
    path("calendar/", EventCalendarView.as_view(), name="calendar"),
    path("new/", EventCreateView.as_view(), name="create"),
    path("<int:pk>/", EventDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", EventUpdateView.as_view(), name="edit"),
    path("<int:pk>/cancel/", EventCancelView.as_view(), name="cancel"),
    path("<int:pk>/rsvp/", RSVPView.as_view(), name="rsvp"),
    path("<int:pk>/attendance/", EventAttendanceView.as_view(), name="attendance"),
]
