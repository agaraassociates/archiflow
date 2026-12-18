import {
    getCalendarEvents,
    getUpcomingCalendarEvents,
    getCalendarEventById,
    createCalendarEvent,
    updateCalendarEvent,
    deleteCalendarEvent,
    isNetworkError,
} from "@/lib/api";
import {
    getCalendarEvents as getOfflineCalendarEvents,
    getUpcomingEvents as getOfflineUpcomingEvents,
} from "@/lib/calendar-events";

/**
 * Loads calendar events from backend API, falling back to mock calendar-events only on genuine network failure.
 * HTTP errors (400, 401, 403, 404, 500) and successful empty results are preserved without mock fallback.
 */
export async function fetchCalendarEvents(params = {}) {
    try {
        const res = await getCalendarEvents(params);
        if (Array.isArray(res?.items)) {
            return res.items;
        }
        return [];
    } catch (error) {
        if (isNetworkError(error)) {
            console.warn("[calendarService] Backend fetch failed due to network failure, falling back to offline events:", error);
            return getOfflineCalendarEvents();
        }
        throw error;
    }
}

/**
 * Loads upcoming events for active projects within a window (default 30 days).
 */
export async function fetchUpcomingCalendarEvents(params = {}) {
    try {
        const res = await getUpcomingCalendarEvents(params);
        if (Array.isArray(res?.items)) {
            return res.items;
        }
        return [];
    } catch (error) {
        if (isNetworkError(error)) {
            console.warn("[calendarService] Upcoming fetch failed due to network failure, falling back to offline events:", error);
            return getOfflineUpcomingEvents(params.limit || 12);
        }
        throw error;
    }
}

/**
 * Fetches a single event by ID.
 */
export async function fetchCalendarEventById(id) {
    if (!id) return null;
    try {
        const event = await getCalendarEventById(id);
        return event ?? null;
    } catch (error) {
        if (isNetworkError(error)) {
            console.warn(`[calendarService] Fetch event ${id} failed due to network failure:`, error);
            const all = getOfflineCalendarEvents();
            return all.find((e) => String(e.id) === String(id)) || null;
        }
        throw error;
    }
}

/**
 * Creates a calendar event via POST /api/calendar/events/.
 */
export async function createEventRecord(payload) {
    return createCalendarEvent(payload);
}

/**
 * Updates a calendar event via PATCH /api/calendar/events/<id>/.
 */
export async function updateEventRecord(id, payload) {
    return updateCalendarEvent(id, payload);
}

/**
 * Soft deletes a calendar event via DELETE /api/calendar/events/<id>/.
 */
export async function deleteEventRecord(id) {
    return deleteCalendarEvent(id);
}

export {
    getCalendarEvents,
    getUpcomingCalendarEvents,
    getCalendarEventById,
    createCalendarEvent,
    updateCalendarEvent,
    deleteCalendarEvent,
};
