"use client";
import { useEffect, useState, useMemo } from "react";
import { Link } from "react-router-dom";
import {
    format,
    addMonths,
    subMonths,
    addWeeks,
    subWeeks,
    addDays,
    subDays,
    startOfWeek,
    endOfWeek,
    startOfMonth,
    endOfMonth,
    eachDayOfInterval,
    isSameMonth,
    isSameDay,
    isToday,
} from "date-fns";
import {
    fetchCalendarEvents,
    fetchUpcomingCalendarEvents,
    deleteEventRecord,
    createEventRecord,
    updateEventRecord,
} from "@/services/calendarService";
import { getProjects, mapApiProjects } from "@/lib/api";
import { PageHeader } from "@/components/templates/page-header";
import { Card, CardContent } from "@/components/common/Card";
import { Badge } from "@/components/common/Badge";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Select } from "@/components/common/Select";
import { Textarea } from "@/components/common/Textarea";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import {
    Calendar,
    ChevronLeft,
    ChevronRight,
    Clock,
    MapPin,
    Folder,
    ExternalLink,
    Trash2,
    Edit3,
    Plus,
} from "lucide-react";
import { toast } from "sonner";
import { cx } from "@/lib/utils";
import "@/assets/styles/pages/CalendarPage.scss";

const TYPE_LABELS = {
    site_visit: "Site Visit",
    milestone: "Milestone",
    meeting: "Meeting",
    client_meeting: "Meeting",
    deadline: "Deadline",
    approval: "Approval",
};

const EVENT_FORM_TYPE_OPTIONS = [
    { value: "meeting", label: "Meeting" },
    { value: "site_visit", label: "Site Visit" },
    { value: "milestone", label: "Milestone" },
];

const TYPE_VARIANTS = {
    site_visit: "secondary",
    milestone: "default",
    meeting: "outline",
    client_meeting: "outline",
    deadline: "destructive",
    approval: "warning",
};

function getDateLabel(viewMode, currentDate) {
    if (viewMode === "month") {
        return format(currentDate, "MMMM yyyy");
    }
    if (viewMode === "week") {
        const weekStart = startOfWeek(currentDate, { weekStartsOn: 1 });
        const weekEnd = endOfWeek(currentDate, { weekStartsOn: 1 });
        if (isSameMonth(weekStart, weekEnd)) {
            return `${format(weekStart, "MMM d")} – ${format(weekEnd, "d, yyyy")}`;
        }
        if (weekStart.getFullYear() === weekEnd.getFullYear()) {
            return `${format(weekStart, "MMM d")} – ${format(weekEnd, "MMM d, yyyy")}`;
        }
        return `${format(weekStart, "MMM d, yyyy")} – ${format(weekEnd, "MMM d, yyyy")}`;
    }
    if (viewMode === "day") {
        return format(currentDate, "EEEE, MMMM d, yyyy");
    }
    return format(currentDate, "MMMM yyyy");
}

function formatEventDate(dateStr) {
    if (!dateStr) return "";
    try {
        const [y, m, d] = dateStr.split("-").map(Number);
        if (!y || !m || !d) return dateStr;
        const dt = new Date(y, m - 1, d);
        return format(dt, "EEEE, MMMM d, yyyy");
    } catch {
        return dateStr;
    }
}

export function CalendarPage() {
    const [events, setEvents] = useState([]);
    const [upcomingCount, setUpcomingCount] = useState(0);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);

    // Phase 1 Calendar State
    const [viewMode, setViewMode] = useState("month"); // "month" | "week" | "day"
    const [currentDate, setCurrentDate] = useState(() => new Date());
    const [timelineScope, setTimelineScope] = useState("month"); // "month" | "all"

    // Phase 2 Event Selection & Details Dialog State
    const [selectedEvent, setSelectedEvent] = useState(null);
    const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
    const [deleting, setDeleting] = useState(false);

    // Phase 3 Event Form State (Add & Edit)
    const [projects, setProjects] = useState([]);
    const [loadingProjects, setLoadingProjects] = useState(false);
    const [eventFormOpen, setEventFormOpen] = useState(false);
    const [formMode, setFormMode] = useState("create"); // "create" | "edit"
    const [editingEvent, setEditingEvent] = useState(null);
    const [formData, setFormData] = useState({
        title: "",
        projectId: "",
        type: "meeting",
        date: "",
        startTime: "",
        endTime: "",
        location: "",
        description: "",
    });
    const [formErrors, setFormErrors] = useState({});
    const [submitting, setSubmitting] = useState(false);

    const refreshEvents = async () => {
        try {
            const [eventsList, upcomingList] = await Promise.all([
                fetchCalendarEvents(),
                fetchUpcomingCalendarEvents({ days: 30, limit: 12 }),
            ]);
            const safeEvents = Array.isArray(eventsList) ? eventsList : [];
            setEvents(safeEvents);

            const hasValidUpcoming = Array.isArray(upcomingList);
            const safeUpcoming = hasValidUpcoming ? upcomingList : [];
            const todayStr = format(new Date(), "yyyy-MM-dd");
            const upcomingFromEvents = safeEvents.filter((e) => e.date >= todayStr);

            setUpcomingCount(
                hasValidUpcoming ? safeUpcoming.length : upcomingFromEvents.length
            );
        } catch (err) {
            console.warn("[CalendarPage] Failed to refresh events:", err);
        }
    };

    useEffect(() => {
        let active = true;
        setLoading(true);
        setError(null);

        Promise.all([
            fetchCalendarEvents(),
            fetchUpcomingCalendarEvents({ days: 30, limit: 12 }),
        ])
            .then(([eventsList, upcomingList]) => {
                if (active) {
                    const safeEvents = Array.isArray(eventsList) ? eventsList : [];
                    setEvents(safeEvents);

                    const hasValidUpcoming = Array.isArray(upcomingList);
                    const safeUpcoming = hasValidUpcoming ? upcomingList : [];
                    const todayStr = format(new Date(), "yyyy-MM-dd");
                    const upcomingFromEvents = safeEvents.filter((e) => e.date >= todayStr);

                    setUpcomingCount(
                        hasValidUpcoming ? safeUpcoming.length : upcomingFromEvents.length
                    );
                    setLoading(false);
                }
            })
            .catch((err) => {
                if (active) {
                    setError(err?.message || "Failed to load calendar events.");
                    setLoading(false);
                }
            });

        return () => {
            active = false;
        };
    }, []);

    // Load projects for event association
    useEffect(() => {
        let active = true;
        setLoadingProjects(true);
        getProjects()
            .then((res) => {
                if (active) {
                    const mapped = mapApiProjects(res);
                    setProjects(Array.isArray(mapped) ? mapped : []);
                    setLoadingProjects(false);
                }
            })
            .catch((err) => {
                if (active) {
                    console.warn("[CalendarPage] Failed to fetch projects:", err);
                    setLoadingProjects(false);
                }
            });
        return () => {
            active = false;
        };
    }, []);

    // Navigation Handlers
    const handlePrev = () => {
        setCurrentDate((prev) => {
            if (viewMode === "week") {
                return subWeeks(prev, 1);
            }
            if (viewMode === "day") {
                return subDays(prev, 1);
            }
            return subMonths(prev, 1);
        });
    };

    const handleNext = () => {
        setCurrentDate((prev) => {
            if (viewMode === "week") {
                return addWeeks(prev, 1);
            }
            if (viewMode === "day") {
                return addDays(prev, 1);
            }
            return addMonths(prev, 1);
        });
    };

    const handleToday = () => {
        setCurrentDate(new Date());
    };

    // Phase 2 Delete Event Handler
    const handleConfirmDelete = async () => {
        if (!selectedEvent?.id) return;
        setDeleting(true);
        try {
            await deleteEventRecord(selectedEvent.id);
            toast.success(`Event "${selectedEvent.title}" deleted.`);
            setEvents((prev) => prev.filter((e) => e.id !== selectedEvent.id));
            setUpcomingCount((prev) => Math.max(0, prev - 1));
            setDeleteConfirmOpen(false);
            setSelectedEvent(null);
        } catch (err) {
            toast.error(err?.message || "Failed to delete calendar event.");
        } finally {
            setDeleting(false);
        }
    };

    // Phase 3 Event Form Open Handlers
    const handleOpenCreate = () => {
        setFormMode("create");
        setEditingEvent(null);
        setFormData({
            title: "",
            projectId: "",
            type: "meeting",
            date: format(currentDate, "yyyy-MM-dd"),
            startTime: "",
            endTime: "",
            location: "",
            description: "",
        });
        setFormErrors({});
        setEventFormOpen(true);
    };

    const handleOpenEdit = () => {
        if (!selectedEvent) return;
        setFormMode("edit");
        setEditingEvent(selectedEvent);
        setFormData({
            title: selectedEvent.title || "",
            projectId: selectedEvent.projectId ? String(selectedEvent.projectId) : "",
            type: selectedEvent.type || "meeting",
            date: selectedEvent.date || "",
            startTime: selectedEvent.startTime || selectedEvent.time || "",
            endTime: selectedEvent.endTime || "",
            location: selectedEvent.location || "",
            description: selectedEvent.description || "",
        });
        setFormErrors({});
        setSelectedEvent(null);
        setEventFormOpen(true);
    };

    // Phase 3 Form Validation
    const validateForm = () => {
        const errors = {};
        if (!formData.title || !formData.title.trim()) {
            errors.title = "Event title is required.";
        }
        if (!formData.projectId) {
            errors.projectId = "Please select a project.";
        }
        if (!formData.type) {
            errors.type = "Please select an event type.";
        }
        if (!formData.date) {
            errors.date = "Event date is required.";
        }
        if (formData.startTime && formData.endTime) {
            const normStart = formData.startTime.padStart(5, "0");
            const normEnd = formData.endTime.padStart(5, "0");
            if (normEnd <= normStart) {
                errors.endTime = "End time must be after start time.";
            }
        }
        return errors;
    };

    // Phase 3 Form Submit Handler
    const handleSubmitForm = async (e) => {
        if (e) e.preventDefault();
        if (submitting) return;

        const errors = validateForm();
        if (Object.keys(errors).length > 0) {
            setFormErrors(errors);
            return;
        }

        setSubmitting(true);
        setFormErrors({});

        try {
            const payload = {
                title: formData.title.trim(),
                projectId: Number(formData.projectId),
                type: formData.type,
                date: formData.date,
                startTime: formData.startTime ? formData.startTime : null,
                endTime: formData.endTime ? formData.endTime : null,
                location: formData.location.trim(),
                description: formData.description.trim(),
            };

            if (formMode === "create") {
                await createEventRecord(payload);
                toast.success("Event created successfully.");
            } else {
                const eventId = editingEvent?.id;
                if (!eventId) {
                    throw new Error("Missing event ID for update.");
                }
                await updateEventRecord(eventId, payload);
                toast.success("Event updated successfully.");
            }

            setEventFormOpen(false);
            setEditingEvent(null);
            setSelectedEvent(null);
            await refreshEvents();
        } catch (err) {
            console.error("[CalendarPage] Event submission failed:", err);
            const apiErrors = err?.errors || err?.data?.errors || err?.response?.data?.errors;
            const fieldErrors = {};
            if (apiErrors && typeof apiErrors === "object" && !Array.isArray(apiErrors)) {
                if (apiErrors.title) {
                    fieldErrors.title = Array.isArray(apiErrors.title) ? apiErrors.title[0] : String(apiErrors.title);
                }
                if (apiErrors.project_id || apiErrors.project || apiErrors.projectId) {
                    const pe = apiErrors.project_id || apiErrors.project || apiErrors.projectId;
                    fieldErrors.projectId = Array.isArray(pe) ? pe[0] : String(pe);
                }
                if (apiErrors.event_type || apiErrors.type) {
                    const te = apiErrors.event_type || apiErrors.type;
                    fieldErrors.type = Array.isArray(te) ? te[0] : String(te);
                }
                if (apiErrors.event_date || apiErrors.date) {
                    const de = apiErrors.event_date || apiErrors.date;
                    fieldErrors.date = Array.isArray(de) ? de[0] : String(de);
                }
                if (apiErrors.start_time || apiErrors.time) {
                    const se = apiErrors.start_time || apiErrors.time;
                    fieldErrors.startTime = Array.isArray(se) ? se[0] : String(se);
                }
                if (apiErrors.end_time) {
                    fieldErrors.endTime = Array.isArray(apiErrors.end_time) ? apiErrors.end_time[0] : String(apiErrors.end_time);
                }
                if (apiErrors.non_field_errors) {
                    fieldErrors.general = Array.isArray(apiErrors.non_field_errors) ? apiErrors.non_field_errors[0] : String(apiErrors.non_field_errors);
                }
            }
            if (Object.keys(fieldErrors).length > 0) {
                setFormErrors(fieldErrors);
            } else {
                setFormErrors({ general: err?.message || "Failed to save calendar event. Please verify inputs and try again." });
            }
        } finally {
            setSubmitting(false);
        }
    };


    // Month grid calculations (Monday - Sunday)
    const calendarDays = useMemo(() => {
        const monthStart = startOfMonth(currentDate);
        const monthEnd = endOfMonth(currentDate);
        const calStart = startOfWeek(monthStart, { weekStartsOn: 1 });
        const calEnd = endOfWeek(monthEnd, { weekStartsOn: 1 });
        return eachDayOfInterval({ start: calStart, end: calEnd });
    }, [currentDate]);

    // Week view calculations (Monday - Sunday)
    const weekDays = useMemo(() => {
        const weekStart = startOfWeek(currentDate, { weekStartsOn: 1 });
        const weekEnd = endOfWeek(currentDate, { weekStartsOn: 1 });
        return eachDayOfInterval({ start: weekStart, end: weekEnd });
    }, [currentDate]);

    // Day view events
    const dayStr = useMemo(() => format(currentDate, "yyyy-MM-dd"), [currentDate]);
    const dayEvents = useMemo(() => events.filter((e) => e.date === dayStr), [events, dayStr]);

    // Timeline view events & dates
    const currentMonthKey = useMemo(() => format(currentDate, "yyyy-MM"), [currentDate]);
    const timelineEvents = useMemo(() => {
        if (timelineScope === "all") {
            return events;
        }
        return events.filter((e) => e.date && e.date.startsWith(currentMonthKey));
    }, [events, timelineScope, currentMonthKey]);

    const timelineDates = useMemo(() => {
        return [...new Set(timelineEvents.map((e) => e.date))].filter(Boolean).sort();
    }, [timelineEvents]);

    return (
        <div className={cx("calendar-page", `calendar-page--${viewMode}`)}>
            <PageHeader
                title="Calendar"
                description="Site visits, milestones, meetings, and approval deadlines"
            >
                <Button
                    onClick={handleOpenCreate}
                    className="calendar-page__add-btn"
                    data-testid="add-event-btn"
                >
                    <Plus className="w-4 h-4 mr-1.5" />
                    Add Event
                </Button>
            </PageHeader>


            <Card className="calendar-page__callout">
                <CardContent className="calendar-page__callout-content">
                    <Calendar className="calendar-page__callout-icon" />
                    <p className="calendar-page__callout-text">
                        <strong>{upcomingCount} upcoming event{upcomingCount === 1 ? "" : "s"}</strong> across active projects — site visits, milestones, and client meetings.
                    </p>
                </CardContent>
            </Card>

            {/* Navigation Toolbar */}
            <div className="calendar-page__toolbar" data-testid="calendar-toolbar">
                <div className="calendar-page__nav-group">
                    <Button
                        variant="outline"
                        size="sm"
                        onClick={handleToday}
                        className="calendar-page__today-btn"
                        data-testid="calendar-today-btn"
                    >
                        Today
                    </Button>
                    <div className="calendar-page__arrow-group">
                        <Button
                            variant="outline"
                            size="icon"
                            onClick={handlePrev}
                            aria-label="Previous"
                            className="calendar-page__nav-arrow"
                            data-testid="calendar-prev-btn"
                        >
                            <ChevronLeft className="calendar-page__nav-icon" />
                        </Button>
                        <Button
                            variant="outline"
                            size="icon"
                            onClick={handleNext}
                            aria-label="Next"
                            className="calendar-page__nav-arrow"
                            data-testid="calendar-next-btn"
                        >
                            <ChevronRight className="calendar-page__nav-icon" />
                        </Button>
                    </div>
                    <h2 className="calendar-page__nav-label" data-testid="calendar-date-label">
                        {getDateLabel(viewMode, currentDate)}
                    </h2>
                </div>

                <Tabs
                    value={viewMode}
                    onValueChange={(val) => {
                        if (val === "month" || val === "week" || val === "day") {
                            setViewMode(val);
                        }
                    }}
                    className="calendar-page__view-tabs"
                    data-testid="calendar-view-tabs"
                >
                    <TabsList className="calendar-page__view-tabs-list">
                        <TabsTrigger value="month" data-testid="tab-month">Month</TabsTrigger>
                        <TabsTrigger value="week" data-testid="tab-week">Week</TabsTrigger>
                        <TabsTrigger value="day" data-testid="tab-day">Day</TabsTrigger>
                    </TabsList>
                </Tabs>
            </div>

            {/* Views Content */}
            {loading ? (
                <Card>
                    <CardContent className="calendar-page__event-content" style={{ padding: "2.5rem", textAlign: "center" }}>
                        <p className="calendar-page__event-project">Loading calendar events...</p>
                    </CardContent>
                </Card>
            ) : error ? (
                <Card>
                    <CardContent className="calendar-page__event-content" style={{ padding: "2.5rem", textAlign: "center" }}>
                        <div style={{ width: "100%" }}>
                            <p className="calendar-page__event-title" style={{ color: "var(--color-danger, #b95c5c)" }}>
                                Failed to load calendar events
                            </p>
                            <p className="calendar-page__event-project" style={{ marginTop: "0.5rem" }}>
                                {error}
                            </p>
                        </div>
                    </CardContent>
                </Card>
            ) : (
                <div className="calendar-page__layout" data-testid="calendar-layout">
                    {/* Left Side: 60% Calendar Main View */}
                    <div className="calendar-page__main">
                        {viewMode === "week" ? (
                            /* Week View */
                            <div className="calendar-page__week-view" data-testid="calendar-week-view">
                                <div className="calendar-page__week-grid">
                                    {weekDays.map((day) => {
                                        const dStr = format(day, "yyyy-MM-dd");
                                        const colEvents = events.filter((e) => e.date === dStr);
                                        const isDayToday = isToday(day);
                                        const isSelected = isSameDay(day, currentDate);

                                        return (
                                            <div
                                                key={dStr}
                                                className={cx(
                                                    "calendar-page__week-col",
                                                    isDayToday && "calendar-page__week-col--today",
                                                    isSelected && "calendar-page__week-col--selected"
                                                )}
                                                data-date={dStr}
                                            >
                                                <button
                                                    type="button"
                                                    className="calendar-page__week-col-header"
                                                    onClick={() => {
                                                        setCurrentDate(day);
                                                        setViewMode("day");
                                                    }}
                                                >
                                                    <span className="calendar-page__week-day-name">{format(day, "EEE")}</span>
                                                    <span
                                                        className={cx(
                                                            "calendar-page__week-day-num",
                                                            isDayToday && "calendar-page__week-day-num--today"
                                                        )}
                                                    >
                                                        {format(day, "d")}
                                                    </span>
                                                    {colEvents.length > 0 && (
                                                        <span className="calendar-page__week-day-badge">
                                                            {colEvents.length}
                                                        </span>
                                                    )}
                                                </button>

                                                <div className="calendar-page__week-col-events">
                                                    {colEvents.length === 0 ? (
                                                        <div className="calendar-page__week-empty">No events</div>
                                                    ) : (
                                                        colEvents.map((e) => (
                                                            <div
                                                                key={e.id}
                                                                role="button"
                                                                tabIndex={0}
                                                                aria-label={`View details for ${e.title}`}
                                                                className={`calendar-page__week-event-card calendar-page__event-type--${e.type || "meeting"}`}
                                                                onClick={(ev) => {
                                                                    ev.stopPropagation();
                                                                    setSelectedEvent(e);
                                                                }}
                                                                onKeyDown={(ev) => {
                                                                    if (ev.key === "Enter" || ev.key === " ") {
                                                                        ev.stopPropagation();
                                                                        ev.preventDefault();
                                                                        setSelectedEvent(e);
                                                                    }
                                                                }}
                                                                data-testid={`week-event-card-${e.id}`}
                                                            >
                                                                <div className="calendar-page__week-event-time-row">
                                                                    <span className="calendar-page__week-event-time">
                                                                        {e.time || "All day"}
                                                                    </span>
                                                                    <Badge
                                                                        variant={TYPE_VARIANTS[e.type] ?? "outline"}
                                                                        className="calendar-page__event-type"
                                                                    >
                                                                        {TYPE_LABELS[e.type] ?? e.type}
                                                                    </Badge>
                                                                </div>
                                                                <p className="calendar-page__week-event-title">{e.title}</p>
                                                                {e.projectName && (
                                                                    <p className="calendar-page__week-event-project">{e.projectName}</p>
                                                                )}
                                                            </div>
                                                        ))
                                                    )}
                                                </div>
                                            </div>
                                        );
                                    })}
                                </div>
                            </div>
                        ) : viewMode === "day" ? (
                            /* Day View */
                            <div className="calendar-page__day-view" data-testid="calendar-day-view">
                                <div className="calendar-page__day-view-header">
                                    <h2 className="calendar-page__day-view-title">
                                        <Calendar />
                                        {format(currentDate, "EEEE, MMMM d, yyyy")}
                                    </h2>
                                    <span className="calendar-page__day-view-count">
                                        {dayEvents.length} event{dayEvents.length === 1 ? "" : "s"} scheduled
                                    </span>
                                </div>

                                {dayEvents.length === 0 ? (
                                    <Card>
                                        <CardContent className="calendar-page__event-content" style={{ padding: "2.5rem", textAlign: "center" }}>
                                            <div style={{ width: "100%" }}>
                                                <p className="calendar-page__event-title">No events scheduled for this day</p>
                                                <p className="calendar-page__event-project" style={{ marginTop: "0.5rem" }}>
                                                    Site visits, milestones, and client meetings will appear here once scheduled.
                                                </p>
                                            </div>
                                        </CardContent>
                                    </Card>
                                ) : (
                                    <div className="calendar-page__events">
                                        {dayEvents.map((e) => (
                                            <Card
                                                key={e.id}
                                                role="button"
                                                tabIndex={0}
                                                aria-label={`View details for ${e.title}`}
                                                className="calendar-page__interactive-card"
                                                onClick={() => setSelectedEvent(e)}
                                                onKeyDown={(ev) => {
                                                    if (ev.key === "Enter" || ev.key === " ") {
                                                        ev.preventDefault();
                                                        setSelectedEvent(e);
                                                    }
                                                }}
                                                data-testid={`day-event-card-${e.id}`}
                                            >
                                                <CardContent className="calendar-page__event-content">
                                                    <div>
                                                        <div className="calendar-page__event-title-row">
                                                            <p className="calendar-page__event-title">{e.title}</p>
                                                            <Badge
                                                                variant={TYPE_VARIANTS[e.type] ?? "outline"}
                                                                className="calendar-page__event-type"
                                                            >
                                                                {TYPE_LABELS[e.type] ?? e.type}
                                                            </Badge>
                                                        </div>
                                                        {e.projectName && (
                                                            <p className="calendar-page__event-project">{e.projectName}</p>
                                                        )}
                                                        {e.location && (
                                                            <p className="calendar-page__event-location">
                                                                <MapPin />
                                                                {e.location}
                                                            </p>
                                                        )}
                                                        {e.description && (
                                                            <p className="calendar-page__event-description">{e.description}</p>
                                                        )}
                                                    </div>
                                                    {e.time && (
                                                        <span className="calendar-page__event-time">
                                                            <Clock className="calendar-page__clock-icon" />
                                                            {e.time}
                                                        </span>
                                                    )}
                                                </CardContent>
                                            </Card>
                                        ))}
                                    </div>
                                )}
                            </div>
                        ) : (
                            /* Month View (Default) */
                            <div className="calendar-page__month-view" data-testid="calendar-month-view">
                                <div className="calendar-page__month-grid">
                                    <div className="calendar-page__month-head">
                                        {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((dayName) => (
                                            <div key={dayName} className="calendar-page__month-weekday">
                                                {dayName}
                                            </div>
                                        ))}
                                    </div>
                                    <div
                                        className="calendar-page__month-body"
                                        style={{ "--calendar-rows": Math.ceil(calendarDays.length / 7) }}
                                    >
                                        {calendarDays.map((day) => {
                                            const dStr = format(day, "yyyy-MM-dd");
                                            const cellEvents = events.filter((e) => e.date === dStr);
                                            const isCurrentMonth = isSameMonth(day, currentDate);
                                            const isDayToday = isToday(day);

                                            return (
                                                <div
                                                    key={dStr}
                                                    className={cx(
                                                        "calendar-page__month-cell",
                                                        !isCurrentMonth && "calendar-page__month-cell--other-month",
                                                        isDayToday && "calendar-page__month-cell--today"
                                                    )}
                                                    onClick={() => {
                                                        setCurrentDate(day);
                                                        setViewMode("day");
                                                    }}
                                                    data-date={dStr}
                                                >
                                                    <div className="calendar-page__month-cell-header">
                                                        <span
                                                            className={cx(
                                                                "calendar-page__month-day-num",
                                                                isDayToday && "calendar-page__month-day-num--today"
                                                            )}
                                                        >
                                                            {format(day, "d")}
                                                        </span>
                                                        {cellEvents.length > 0 && (
                                                            <span className="calendar-page__month-cell-count">
                                                                {cellEvents.length}
                                                            </span>
                                                        )}
                                                    </div>

                                                    <div className="calendar-page__month-cell-events">
                                                        {cellEvents.slice(0, 3).map((e) => (
                                                            <div
                                                                key={e.id}
                                                                role="button"
                                                                tabIndex={0}
                                                                aria-label={`View details for ${e.title}`}
                                                                className={`calendar-page__month-pill calendar-page__month-pill--${e.type || "meeting"}`}
                                                                title={`${e.time ? e.time + " " : ""}${e.title}${e.projectName ? " • " + e.projectName : ""}`}
                                                                onClick={(ev) => {
                                                                    ev.stopPropagation();
                                                                    setSelectedEvent(e);
                                                                }}
                                                                onKeyDown={(ev) => {
                                                                    if (ev.key === "Enter" || ev.key === " ") {
                                                                        ev.stopPropagation();
                                                                        ev.preventDefault();
                                                                        setSelectedEvent(e);
                                                                    }
                                                                }}
                                                                data-testid={`month-event-pill-${e.id}`}
                                                            >
                                                                {e.time && (
                                                                    <span className="calendar-page__month-pill-time">{e.time}</span>
                                                                )}
                                                                <span className="calendar-page__month-pill-title">{e.title}</span>
                                                            </div>
                                                        ))}
                                                        {cellEvents.length > 3 && (
                                                            <div className="calendar-page__month-pill-more">
                                                                +{cellEvents.length - 3} more
                                                            </div>
                                                        )}
                                                    </div>
                                                </div>
                                            );
                                        })}
                                    </div>
                                </div>
                            </div>
                        )}
                    </div>

                    {/* Right Side: 40% Dedicated Timeline Panel */}
                    <aside
                        className="calendar-page__timeline-panel"
                        data-testid="calendar-timeline-view"
                        aria-label="Calendar events timeline"
                    >
                        <div className="calendar-page__timeline-header">
                            <div className="calendar-page__timeline-title-wrap">
                                <h3 className="calendar-page__timeline-title">
                                    <Clock className="calendar-page__timeline-title-icon" />
                                    Timeline
                                </h3>
                                <span className="calendar-page__timeline-count">
                                    {timelineEvents.length} event{timelineEvents.length === 1 ? "" : "s"}
                                    {timelineScope === "month"
                                        ? ` in ${format(currentDate, "MMMM yyyy")}`
                                        : " across all dates"}
                                </span>
                            </div>
                            <div className="calendar-page__timeline-actions">
                                <Button
                                    variant="outline"
                                    size="sm"
                                    onClick={() =>
                                        setTimelineScope((prev) => (prev === "month" ? "all" : "month"))
                                    }
                                    data-testid="timeline-scope-btn"
                                    className="calendar-page__timeline-scope-btn"
                                >
                                    {timelineScope === "month"
                                        ? "View all dates"
                                        : `Filter to ${format(currentDate, "MMMM yyyy")}`}
                                </Button>
                            </div>
                        </div>

                        <div className="calendar-page__timeline-scrollable">
                            {timelineDates.length === 0 ? (
                                <Card className="calendar-page__timeline-empty-card">
                                    <CardContent className="calendar-page__event-content" style={{ padding: "2rem", textAlign: "center" }}>
                                        <div style={{ width: "100%" }}>
                                            <p className="calendar-page__event-title">
                                                No events scheduled for {format(currentDate, "MMMM yyyy")}
                                            </p>
                                            <p className="calendar-page__event-project" style={{ marginTop: "0.5rem" }}>
                                                There are no site visits, milestones, or meetings scheduled for this month.
                                            </p>
                                            <Button
                                                variant="outline"
                                                size="sm"
                                                style={{ marginTop: "1rem" }}
                                                onClick={() => setTimelineScope("all")}
                                            >
                                                View all scheduled events
                                            </Button>
                                        </div>
                                    </CardContent>
                                </Card>
                            ) : (
                                <div className="calendar-page__timeline">
                                    {timelineDates.map((date) => {
                                        const listForDate = timelineEvents.filter((e) => e.date === date);
                                        return (
                                            <section key={date} data-date={date} className="calendar-page__timeline-section">
                                                <h4 className="calendar-page__day-title">
                                                    <Calendar />
                                                    {date}
                                                </h4>
                                                <div className="calendar-page__events">
                                                    {listForDate.map((e) => (
                                                        <Card
                                                            key={e.id}
                                                            role="button"
                                                            tabIndex={0}
                                                            aria-label={`View details for ${e.title}`}
                                                            className="calendar-page__interactive-card"
                                                            onClick={() => setSelectedEvent(e)}
                                                            onKeyDown={(ev) => {
                                                                if (ev.key === "Enter" || ev.key === " ") {
                                                                    ev.preventDefault();
                                                                    setSelectedEvent(e);
                                                                }
                                                            }}
                                                            data-testid={`timeline-event-card-${e.id}`}
                                                        >
                                                            <CardContent className="calendar-page__event-content">
                                                                <div>
                                                                    <div className="calendar-page__event-title-row">
                                                                        <p className="calendar-page__event-title">{e.title}</p>
                                                                        <Badge
                                                                            variant={TYPE_VARIANTS[e.type] ?? "outline"}
                                                                            className="calendar-page__event-type"
                                                                        >
                                                                            {TYPE_LABELS[e.type] ?? e.type}
                                                                        </Badge>
                                                                    </div>
                                                                    {e.projectName && (
                                                                        <p className="calendar-page__event-project">{e.projectName}</p>
                                                                    )}
                                                                    {e.location && (
                                                                        <p className="calendar-page__event-location">
                                                                            <MapPin />
                                                                            {e.location}
                                                                        </p>
                                                                    )}
                                                                </div>
                                                                {e.time && (
                                                                    <span className="calendar-page__event-time">{e.time}</span>
                                                                )}
                                                            </CardContent>
                                                        </Card>
                                                    ))}
                                                </div>
                                            </section>
                                        );
                                    })}
                                </div>
                            )}
                        </div>
                    </aside>
                </div>
            )}

            {/* Phase 2: Event Details Accessible Dialog */}
            <Dialog
                open={Boolean(selectedEvent)}
                onOpenChange={(open) => {
                    if (!open) {
                        setSelectedEvent(null);
                        setDeleteConfirmOpen(false);
                    }
                }}
            >
                <DialogContent className="calendar-event-dialog" data-testid="event-details-dialog">
                    <DialogHeader className="calendar-event-dialog__header">
                        <div className="calendar-event-dialog__badge-row">
                            <Badge
                                variant={TYPE_VARIANTS[selectedEvent?.type] ?? "outline"}
                                className="calendar-event-dialog__badge"
                            >
                                {TYPE_LABELS[selectedEvent?.type] ?? selectedEvent?.type}
                            </Badge>
                            {selectedEvent?.date && (
                                <span className="calendar-event-dialog__date-badge">
                                    {formatEventDate(selectedEvent.date)}
                                </span>
                            )}
                        </div>
                        <DialogTitle className="calendar-event-dialog__title">
                            {selectedEvent?.title}
                        </DialogTitle>
                    </DialogHeader>

                    <div className="calendar-event-dialog__body">
                        {/* Time */}
                        <div className="calendar-event-dialog__field">
                            <Clock className="calendar-event-dialog__field-icon" />
                            <div className="calendar-event-dialog__field-content">
                                <span className="calendar-event-dialog__field-label">Time</span>
                                <span className="calendar-event-dialog__field-value">
                                    {selectedEvent?.startTime && selectedEvent?.endTime
                                        ? `${selectedEvent.startTime} – ${selectedEvent.endTime}`
                                        : selectedEvent?.time
                                        ? selectedEvent.time
                                        : "All day"}
                                </span>
                            </div>
                        </div>

                        {/* Project */}
                        {(selectedEvent?.projectName || selectedEvent?.projectId) && (
                            <div className="calendar-event-dialog__field">
                                <Folder className="calendar-event-dialog__field-icon" />
                                <div className="calendar-event-dialog__field-content">
                                    <span className="calendar-event-dialog__field-label">Project</span>
                                    {selectedEvent?.projectId ? (
                                        <Link
                                            to={`/app/projects/${selectedEvent.projectId}`}
                                            className="calendar-event-dialog__project-link"
                                            data-testid="event-project-link"
                                        >
                                            <span>{selectedEvent.projectName || `Project #${selectedEvent.projectId}`}</span>
                                            <ExternalLink className="calendar-event-dialog__link-icon" />
                                        </Link>
                                    ) : (
                                        <span className="calendar-event-dialog__field-value">
                                            {selectedEvent.projectName}
                                        </span>
                                    )}
                                </div>
                            </div>
                        )}

                        {/* Location */}
                        {selectedEvent?.location ? (
                            <div className="calendar-event-dialog__field">
                                <MapPin className="calendar-event-dialog__field-icon" />
                                <div className="calendar-event-dialog__field-content">
                                    <span className="calendar-event-dialog__field-label">Location</span>
                                    <span className="calendar-event-dialog__field-value">
                                        {selectedEvent.location}
                                    </span>
                                </div>
                            </div>
                        ) : null}

                        {/* Description */}
                        {selectedEvent?.description ? (
                            <div className="calendar-event-dialog__field calendar-event-dialog__field--description">
                                <div className="calendar-event-dialog__description-box">
                                    <span className="calendar-event-dialog__field-label">Description / Notes</span>
                                    <p className="calendar-event-dialog__description-text">
                                        {selectedEvent.description}
                                    </p>
                                </div>
                            </div>
                        ) : null}
                    </div>

                    {/* Actions Footer */}
                    <div className="calendar-event-dialog__footer">
                        <div className="calendar-event-dialog__footer-left">
                            <Button
                                variant="destructive"
                                size="sm"
                                onClick={() => setDeleteConfirmOpen(true)}
                                data-testid="event-delete-trigger"
                            >
                                <Trash2 className="w-3.5 h-3.5 mr-1" />
                                Delete
                            </Button>
                        </div>
                        <div className="calendar-event-dialog__footer-right">
                            <Button
                                variant="outline"
                                size="sm"
                                onClick={handleOpenEdit}
                                data-testid="event-edit-btn"
                            >
                                <Edit3 className="w-3.5 h-3.5 mr-1" />
                                Edit
                            </Button>
                            <Button
                                variant="outline"
                                size="sm"
                                onClick={() => setSelectedEvent(null)}
                                data-testid="event-close-btn"
                            >
                                Close
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>

            {/* Phase 2: Delete Confirmation Dialog */}
            <Dialog open={deleteConfirmOpen} onOpenChange={setDeleteConfirmOpen}>
                <DialogContent className="calendar-delete-dialog" data-testid="delete-confirm-dialog">
                    <DialogHeader>
                        <DialogTitle>Delete Calendar Event</DialogTitle>
                    </DialogHeader>
                    <p className="calendar-delete-dialog__message">
                        Are you sure you want to delete <strong>"{selectedEvent?.title}"</strong>? This will remove the event from active project schedules.
                    </p>
                    <div className="calendar-delete-dialog__actions">
                        <Button
                            variant="outline"
                            size="sm"
                            onClick={() => setDeleteConfirmOpen(false)}
                            disabled={deleting}
                        >
                            Cancel
                        </Button>
                        <Button
                            variant="destructive"
                            size="sm"
                            onClick={handleConfirmDelete}
                            disabled={deleting}
                            data-testid="confirm-delete-btn"
                        >
                            {deleting ? "Deleting..." : "Confirm Delete"}
                        </Button>
                    </div>
                </DialogContent>
            </Dialog>

            {/* Phase 3: Add & Edit Event Form Dialog */}
            <Dialog
                open={eventFormOpen}
                onOpenChange={(open) => {
                    if (!submitting) {
                        setEventFormOpen(open);
                        if (!open) {
                            setEditingEvent(null);
                            setFormErrors({});
                        }
                    }
                }}
            >
                <DialogContent
                    className="calendar-form-dialog"
                    data-testid="calendar-event-form-dialog"
                >
                    <DialogHeader>
                        <DialogTitle data-testid="calendar-form-title">
                            {formMode === "create" ? "Add Event" : "Edit Event"}
                        </DialogTitle>
                        <p className="calendar-form-dialog__description">
                            {formMode === "create"
                                ? "Schedule site visits, milestones, and client meetings across active projects."
                                : "Update event details, date, or timing."}
                        </p>
                    </DialogHeader>

                    <form onSubmit={handleSubmitForm} className="calendar-form" noValidate>
                        {formErrors.general && (
                            <div
                                className="calendar-form__error-banner"
                                role="alert"
                                data-testid="form-general-error"
                            >
                                {formErrors.general}
                            </div>
                        )}

                        {/* Title */}
                        <div className="calendar-form__field">
                            <Label htmlFor="calendar-event-title">
                                Title <span aria-hidden="true" style={{ color: "var(--color-danger, #b95c5c)" }}>*</span>
                            </Label>
                            <Input
                                id="calendar-event-title"
                                type="text"
                                placeholder="e.g. Budget discussion or Foundation Complete"
                                value={formData.title}
                                onChange={(e) => {
                                    setFormData((prev) => ({ ...prev, title: e.target.value }));
                                    if (formErrors.title) {
                                        setFormErrors((prev) => ({ ...prev, title: null }));
                                    }
                                }}
                                disabled={submitting}
                                maxLength={255}
                                aria-invalid={Boolean(formErrors.title)}
                                data-testid="event-form-title"
                                required
                            />
                            {formErrors.title && (
                                <span className="calendar-form__field-error" role="alert" data-testid="error-title">
                                    {formErrors.title}
                                </span>
                            )}
                        </div>

                        {/* Project & Event Type Grid */}
                        <div className="calendar-form__grid">
                            <div className="calendar-form__field">
                                <Label htmlFor="calendar-event-project">
                                    Project <span aria-hidden="true" style={{ color: "var(--color-danger, #b95c5c)" }}>*</span>
                                </Label>
                                <Select
                                    id="calendar-event-project"
                                    value={formData.projectId}
                                    onChange={(e) => {
                                        setFormData((prev) => ({ ...prev, projectId: e.target.value }));
                                        if (formErrors.projectId) {
                                            setFormErrors((prev) => ({ ...prev, projectId: null }));
                                        }
                                    }}
                                    disabled={submitting}
                                    aria-invalid={Boolean(formErrors.projectId)}
                                    data-testid="event-form-project"
                                    required
                                >
                                    <option value="">
                                        {loadingProjects ? "Loading projects..." : "Select a project..."}
                                    </option>
                                    {projects.map((p) => (
                                        <option key={p.id} value={p.id}>
                                            {p.name}
                                        </option>
                                    ))}
                                    {formData.projectId && !projects.some((p) => String(p.id) === String(formData.projectId)) && (
                                        <option value={formData.projectId}>
                                            {editingEvent?.projectName || `Project #${formData.projectId}`}
                                        </option>
                                    )}
                                </Select>
                                {formErrors.projectId && (
                                    <span className="calendar-form__field-error" role="alert" data-testid="error-project">
                                        {formErrors.projectId}
                                    </span>
                                )}
                            </div>

                            <div className="calendar-form__field">
                                <Label htmlFor="calendar-event-type">
                                    Event Type <span aria-hidden="true" style={{ color: "var(--color-danger, #b95c5c)" }}>*</span>
                                </Label>
                                <Select
                                    id="calendar-event-type"
                                    value={formData.type}
                                    onChange={(e) => {
                                        setFormData((prev) => ({ ...prev, type: e.target.value }));
                                        if (formErrors.type) {
                                            setFormErrors((prev) => ({ ...prev, type: null }));
                                        }
                                    }}
                                    disabled={submitting}
                                    aria-invalid={Boolean(formErrors.type)}
                                    data-testid="event-form-type"
                                    required
                                >
                                    {EVENT_FORM_TYPE_OPTIONS.map((opt) => (
                                        <option key={opt.value} value={opt.value}>
                                            {opt.label}
                                        </option>
                                    ))}
                                </Select>
                                {formErrors.type && (
                                    <span className="calendar-form__field-error" role="alert" data-testid="error-type">
                                        {formErrors.type}
                                    </span>
                                )}
                            </div>
                        </div>

                        {/* Event Date & Times Grid */}
                        <div className="calendar-form__grid calendar-form__grid--date-times">
                            <div className="calendar-form__field">
                                <Label htmlFor="calendar-event-date">
                                    Event Date <span aria-hidden="true" style={{ color: "var(--color-danger, #b95c5c)" }}>*</span>
                                </Label>
                                <Input
                                    id="calendar-event-date"
                                    type="date"
                                    value={formData.date}
                                    onChange={(e) => {
                                        setFormData((prev) => ({ ...prev, date: e.target.value }));
                                        if (formErrors.date) {
                                            setFormErrors((prev) => ({ ...prev, date: null }));
                                        }
                                    }}
                                    disabled={submitting}
                                    aria-invalid={Boolean(formErrors.date)}
                                    data-testid="event-form-date"
                                    required
                                />
                                {formErrors.date && (
                                    <span className="calendar-form__field-error" role="alert" data-testid="error-date">
                                        {formErrors.date}
                                    </span>
                                )}
                            </div>

                            <div className="calendar-form__field">
                                <Label htmlFor="calendar-event-start-time">Start Time</Label>
                                <Input
                                    id="calendar-event-start-time"
                                    type="time"
                                    value={formData.startTime}
                                    onChange={(e) => {
                                        setFormData((prev) => ({ ...prev, startTime: e.target.value }));
                                        if (formErrors.startTime || formErrors.endTime) {
                                            setFormErrors((prev) => ({ ...prev, startTime: null, endTime: null }));
                                        }
                                    }}
                                    disabled={submitting}
                                    data-testid="event-form-start-time"
                                />
                            </div>

                            <div className="calendar-form__field">
                                <Label htmlFor="calendar-event-end-time">End Time</Label>
                                <Input
                                    id="calendar-event-end-time"
                                    type="time"
                                    value={formData.endTime}
                                    onChange={(e) => {
                                        setFormData((prev) => ({ ...prev, endTime: e.target.value }));
                                        if (formErrors.endTime) {
                                            setFormErrors((prev) => ({ ...prev, endTime: null }));
                                        }
                                    }}
                                    disabled={submitting}
                                    aria-invalid={Boolean(formErrors.endTime)}
                                    data-testid="event-form-end-time"
                                />
                                {formErrors.endTime && (
                                    <span className="calendar-form__field-error" role="alert" data-testid="error-end-time">
                                        {formErrors.endTime}
                                    </span>
                                )}
                            </div>
                        </div>

                        {/* Location */}
                        <div className="calendar-form__field">
                            <Label htmlFor="calendar-event-location">Location</Label>
                            <Input
                                id="calendar-event-location"
                                type="text"
                                placeholder="e.g. Site Office, Conference Room A, or Client Residence"
                                value={formData.location}
                                onChange={(e) => setFormData((prev) => ({ ...prev, location: e.target.value }))}
                                disabled={submitting}
                                maxLength={255}
                                data-testid="event-form-location"
                            />
                        </div>

                        {/* Description */}
                        <div className="calendar-form__field">
                            <Label htmlFor="calendar-event-description">Description / Notes</Label>
                            <Textarea
                                id="calendar-event-description"
                                placeholder="Add agendas, attendee notes, or site preparation instructions..."
                                value={formData.description}
                                onChange={(e) => setFormData((prev) => ({ ...prev, description: e.target.value }))}
                                disabled={submitting}
                                rows={3}
                                data-testid="event-form-description"
                            />
                        </div>

                        {/* Actions Footer */}
                        <div className="calendar-form__footer">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => {
                                    setEventFormOpen(false);
                                    setEditingEvent(null);
                                    setFormErrors({});
                                }}
                                disabled={submitting}
                                data-testid="event-form-cancel-btn"
                            >
                                Cancel
                            </Button>
                            <Button
                                type="submit"
                                disabled={submitting}
                                data-testid="event-form-submit-btn"
                            >
                                {submitting
                                    ? "Saving..."
                                    : formMode === "create"
                                    ? "Create Event"
                                    : "Save Changes"}
                            </Button>
                        </div>
                    </form>
                </DialogContent>
            </Dialog>

        </div>
    );
}
