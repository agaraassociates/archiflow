import { CURRENT_USER } from "@/lib/constants";

/** Weather block — no backend source in current project scope; preserves hero layout. */
export const DASHBOARD_UI_WEATHER = {
    city: "Mumbai",
    temperature: 31,
    condition: "Partly Cloudy",
    humidity: 72,
    icon: "partly_cloudy",
};

/**
 * Progress / on-track values with no backend field in current project scope.
 * These are decorative placeholders only (not live business metrics).
 */
export const DASHBOARD_UI_PROGRESS_PLACEHOLDERS = {
    design: 35,
    onBudget: 92,
    onTrack: 87,
};

export const DASHBOARD_UI_USER_ROLE = CURRENT_USER.role;

export const DASHBOARD_UI_USER_AVATAR = CURRENT_USER.avatar;
