/**
 * Calendar API response mappers.
 * Normalizes live events from Django /api/calendar/ endpoints
 * for CalendarPage and calendar services.
 */

function formatEventTime(timeStr) {
    if (!timeStr) return "";
    const trimmed = String(timeStr).trim();
    // Normalize "HH:MM:SS" to "HH:MM"
    if (/^\d{1,2}:\d{2}:\d{2}$/.test(trimmed)) {
        return trimmed.slice(0, 5);
    }
    return trimmed;
}

export function mapApiCalendarEvent(raw) {
    if (!raw) return null;

    const id = raw.id != null ? raw.id : null;
    const title = raw.title || "Untitled Event";
    const date = raw.date || raw.eventDate || raw.event_date || "";
    const rawTime = raw.time || raw.startTime || raw.start_time || "";
    const time = formatEventTime(rawTime);

    // Normalize event type: backend serializer sends "meeting", "site_visit", or "milestone"
    let type = (raw.type || raw.eventType || raw.event_type || "meeting").toLowerCase();
    if (type === "client_meeting") {
        type = "meeting";
    }

    const projectObj = typeof raw.project === "object" && raw.project !== null ? raw.project : {};
    const projectId = raw.projectId ?? raw.project_id ?? projectObj.id ?? null;
    const projectName = raw.projectName || raw.project_name || projectObj.name || (projectId ? `Project #${projectId}` : "");
    const location = raw.location || "";
    const description = raw.description || "";
    const createdAt = raw.createdAt || raw.created_at || "";
    const updatedAt = raw.updatedAt || raw.updated_at || "";
    const rawEndTime = raw.endTime || raw.end_time || "";
    const endTime = formatEventTime(rawEndTime);
    const startTime = time;

    return {
        id,
        title,
        date,
        time,
        startTime,
        endTime,
        type,
        projectId,
        projectName,
        location,
        description,
        project: raw.project || null,
        createdAt,
        updatedAt,
    };
}

export function mapApiCalendarEvents(raw) {
    if (!raw) return [];
    const list = Array.isArray(raw)
        ? raw
        : Array.isArray(raw?.data)
            ? raw.data
            : Array.isArray(raw?.results)
                ? raw.results
                : [];
    return list.map(mapApiCalendarEvent).filter(Boolean);
}

export function mapCalendarEventToApi(payload) {
    if (!payload) return {};
    const body = {};

    if (payload.title !== undefined) {
        body.title = payload.title != null ? String(payload.title).trim() : "";
    }

    const rawProjectId = payload.projectId !== undefined ? payload.projectId : payload.project_id;
    if (rawProjectId !== undefined && rawProjectId !== null && rawProjectId !== "") {
        body.project_id = Number(rawProjectId);
    }

    const rawType = payload.type !== undefined ? payload.type : (payload.eventType !== undefined ? payload.eventType : payload.event_type);
    if (rawType !== undefined && rawType !== null && rawType !== "") {
        const normType = String(rawType).toLowerCase();
        body.event_type = normType === "meeting" ? "client_meeting" : normType;
    }

    const rawDate = payload.date !== undefined ? payload.date : (payload.eventDate !== undefined ? payload.eventDate : payload.event_date);
    if (rawDate !== undefined && rawDate !== null && rawDate !== "") {
        body.event_date = String(rawDate);
    }

    const rawTime = payload.startTime !== undefined ? payload.startTime : (payload.time !== undefined ? payload.time : payload.start_time);
    if (rawTime !== undefined) {
        if (rawTime === null || String(rawTime).trim() === "") {
            body.start_time = null;
        } else {
            let t = String(rawTime).trim();
            if (/^\d{1,2}:\d{2}$/.test(t)) {
                t = `${t.padStart(5, "0")}:00`;
            }
            body.start_time = t;
        }
    }

    const rawEndTime = payload.endTime !== undefined ? payload.endTime : payload.end_time;
    if (rawEndTime !== undefined) {
        if (rawEndTime === null || String(rawEndTime).trim() === "") {
            body.end_time = null;
        } else {
            let t = String(rawEndTime).trim();
            if (/^\d{1,2}:\d{2}$/.test(t)) {
                t = `${t.padStart(5, "0")}:00`;
            }
            body.end_time = t;
        }
    }

    if (payload.location !== undefined) {
        body.location = payload.location != null ? String(payload.location).trim() : "";
    }
    if (payload.description !== undefined) {
        body.description = payload.description != null ? String(payload.description).trim() : "";
    }

    return body;
}
