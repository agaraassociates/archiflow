import {
    LayoutGrid,
    FolderKanban,
    Users,
    Palette,
    FileText,
    ClipboardList,
    Package,
    ShoppingCart,
    Truck,
    HardHat,
    Settings,
    Folder,
    CheckSquare,
    UserCog,
    CalendarDays,
    Receipt,
    MessageSquare,
    User,
    LogOut,
} from "lucide-react";

import {
    hasAnyPermission,
    isClientUser,
    isFounder,
    isStudioStaff,
    isUserActive,
} from "@/lib/auth/permissions";

export const NAV_ITEMS = [
    { title: "Dashboard", href: "/dashboard", icon: LayoutGrid, group: "Main", requiredPermissions: null },
    { title: "Projects", href: "/app/projects", icon: FolderKanban, group: "Main", requiredPermissions: ["projects.view"] },
    { title: "Clients", href: "/clients", icon: Users, group: "Main", requiredPermissions: ["clients.view"] },
    { title: "Design", href: "/design-studio", icon: Palette, group: "Design & Estimation", requiredPermissions: ["designs.view"] },
    { title: "BOQ", href: "/boq", icon: ClipboardList, group: "Design & Estimation", requiredPermissions: ["boq.view"] },
    { title: "Quotations", href: "/quotations", icon: FileText, group: "Design & Estimation", requiredPermissions: ["quotations.view"] },
    { title: "Material Library", href: "/materials", icon: Package, group: "Execution", requiredPermissions: ["materials.view"] },
    { title: "Documents", href: "/documents", icon: Folder, group: "Business", requiredPermissions: ["documents.view"] },
    { title: "Calendar", href: "/calendar", icon: CalendarDays, group: "Business", requiredPermissions: ["calendar.view"] },
    { title: "Settings", href: "/settings", icon: Settings, group: "System", requiredPermissions: ["settings.view"] },
];

export function getAuthorizedNavItems(user) {
    if (!user || !isUserActive(user)) {
        return [];
    }
    if (isClientUser(user)) {
        return CLIENT_NAV_ITEMS;
    }
    if (!isStudioStaff(user)) {
        return [];
    }
    return NAV_ITEMS.filter((item) => {
        if (item.requireFounder && !isFounder(user)) {
            return false;
        }
        if (Array.isArray(item.requiredPermissions) && item.requiredPermissions.length > 0) {
            return hasAnyPermission(user, item.requiredPermissions);
        }
        return true;
    });
}

export const CLIENT_NAV_ITEMS = [
    { title: "Dashboard", href: "/dashboard", icon: LayoutGrid, group: "Overview" },
    { title: "My Projects", href: "/app/projects", icon: FolderKanban, group: "Overview" },
    { title: "Progress & Milestones", href: "/site-progress", icon: CheckSquare, group: "Tracking & Assets" },
    { title: "Documents & Photos", href: "/documents", icon: Folder, group: "Tracking & Assets" },
    { title: "Invoices & Payments", href: "/finance", icon: Receipt, group: "Finance & Support" },
    { title: "Queries & Communication", href: "/client/queries", icon: MessageSquare, group: "Finance & Support" },
    {
        title: "Settings",
        href: "/settings",
        icon: Settings,
        group: "Account",
        subItems: [
            { title: "My Profile", href: "/settings", icon: User },
            { title: "Logout", action: "logout", icon: LogOut },
        ],
    },
];

export function isNavItemActive(itemHref, location) {
    if (!itemHref || !location) return false;
    const { pathname, search = "" } = location;

    if (itemHref.includes("?")) {
        const [basePath, queryString] = itemHref.split("?");
        return pathname === basePath && search.includes(queryString);
    }

    if (itemHref === "/dashboard") {
        return pathname === "/dashboard";
    }

    if (itemHref === "/app/projects") {
        return pathname.startsWith("/app/projects");
    }

    return pathname === itemHref || (itemHref !== "/" && pathname.startsWith(itemHref));
}
export const APP_NAME = "ArchiFlow";
export const APP_TAGLINE = "Project & Business Management Platform";
export const APP_LOGO = "/archiflow-logo.png";
export const PROJECT_STATUS_LABELS = {
    planning: "Planning",
    in_progress: "In Progress",
    on_hold: "On Hold",
    completed: "Completed",
    cancelled: "Cancelled",
    active: "Active",
    concept: "Concept",
    design_dev: "Design Development",
    execution: "Execution",
    handover: "Handover",
};
export const QUOTATION_STATUS_LABELS = {
    draft: "Draft",
    sent: "Sent",
    approved: "Approved",
    rejected: "Rejected",
};
export const QUERY_STATUS_LABELS = {
    open: "Open",
    in_progress: "In Progress",
    resolved: "Resolved",
    closed: "Closed",
};
export const CHART_COLORS = ["#A07A4B", "#6A8BA8", "#5D8A63", "#C88A3D", "#B95C5C", "#E6E0D9"];
export const COLORS = {
    primary: "#E6E0D9",
    secondary: "#D6D0CA",
    accent: "#A07A4B",
    background: "#F7F5F2",
    surface: "#EFEBE6",
    surfaceHover: "#E6E0D9",
    heading: "#000000",
    body: "#000000",
    muted: "#000000",
    border: "#C9C1BA",
    divider: "#DDD6CF",
    success: "#5D8A63",
    warning: "#C88A3D",
    danger: "#B95C5C",
    info: "#6A8BA8",
};
export const CURRENT_USER = {
    id: "user-1",
    name: "Adarsh P",
    email: "adarsh@agaraassociates.com",
    role: "Principal Architect",
    avatar: "/adarsh-profile.png",
};
export const CURRENT_STUDIO = "Agara Associates";
export const DEFAULT_PROJECT_ID = "proj-skyline-villa";
