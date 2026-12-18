import { clsx } from "clsx";

/** BEM / SCSS class combiner */
export function cx(...inputs) {
    return clsx(inputs);
}

export function formatCurrency(amount) {
    const val = Number(amount ?? 0);
    if (isNaN(val)) return "₹0";
    if (val >= 10000000) {
        return `₹${(val / 10000000).toFixed(2)}Cr`;
    }
    if (val >= 100000) {
        return `₹${(val / 100000).toFixed(1)}L`;
    }
    if (val >= 1000) {
        return `₹${(val / 1000).toFixed(1)}K`;
    }
    return `₹${val.toLocaleString("en-IN")}`;
}

export function formatPercent(value) {
    const val = Number(value ?? 0);
    if (isNaN(val)) return "0.0%";
    return `${val > 0 ? "+" : ""}${val.toFixed(1)}%`;
}

export function getInitials(name) {
    if (!name || typeof name !== "string") return "";
    return name
        .split(" ")
        .filter(Boolean)
        .map((n) => n[0])
        .join("")
        .toUpperCase()
        .slice(0, 2);
}

export function formatRelativeTime(dateValue) {
    if (!dateValue) return "—";
    const date = new Date(dateValue);
    if (Number.isNaN(date.getTime())) return String(dateValue);

    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    if (diffMs < 0) {
        return date.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
    }

    const diffSeconds = Math.floor(diffMs / 1000);
    const diffMinutes = Math.floor(diffSeconds / 60);
    const diffHours = Math.floor(diffMinutes / 60);
    const diffDays = Math.floor(diffHours / 24);
    const diffWeeks = Math.floor(diffDays / 7);
    const diffMonths = Math.floor(diffDays / 30);
    const diffYears = Math.floor(diffDays / 365);

    if (diffSeconds < 60) return "just now";
    if (diffMinutes === 1) return "1 minute ago";
    if (diffMinutes < 60) return `${diffMinutes} minutes ago`;
    if (diffHours === 1) return "1 hour ago";
    if (diffHours < 24) return `${diffHours} hours ago`;
    if (diffDays === 1) return "yesterday";
    if (diffDays < 7) return `${diffDays} days ago`;
    if (diffWeeks === 1) return "1 week ago";
    if (diffWeeks < 4) return `${diffWeeks} weeks ago`;
    if (diffMonths === 1) return "1 month ago";
    if (diffMonths < 12) return `${diffMonths} months ago`;
    if (diffYears === 1) return "1 year ago";
    return `${diffYears} years ago`;
}

export function formatExactDateTime(dateValue) {
    if (!dateValue) return "";
    const date = new Date(dateValue);
    if (Number.isNaN(date.getTime())) return String(dateValue);
    return date.toLocaleString("en-US", {
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "numeric",
        minute: "2-digit",
        hour12: true,
    });
}

