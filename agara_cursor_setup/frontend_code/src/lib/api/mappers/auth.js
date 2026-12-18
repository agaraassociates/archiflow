import {
    isClientUser,
    isStudioStaff,
    normalizeRestrictions,
    normalizeUserRole,
} from "@/lib/auth/permissions";

export { isClientUser, isStudioStaff };

function parseFounderSlot(raw) {
    const slot = raw?.founderSlot ?? raw?.founder_slot;
    if (slot === null || slot === undefined || slot === "") {
        return null;
    }
    const num = typeof slot === "number" ? slot : Number(slot);
    return Number.isInteger(num) && num > 0 ? num : null;
}

export function mapApiUser(user) {
    if (!user || typeof user !== "object" || Array.isArray(user)) {
        return null;
    }

    const firstName = typeof (user.firstName ?? user.first_name) === "string"
        ? (user.firstName ?? user.first_name).trim()
        : "";
    const lastName = typeof (user.lastName ?? user.last_name) === "string"
        ? (user.lastName ?? user.last_name).trim()
        : "";
    const nameParts = [firstName, lastName].filter(Boolean);
    const fullName = nameParts.join(" ").trim();
    const email = typeof user.email === "string" ? user.email : "";
    const fallbackName = typeof user.name === "string" && !user.name.includes("@") ? user.name.trim() : "";
    const name = fullName || fallbackName || email;
    const rawRole = normalizeUserRole(user);

    const client = user.client && typeof user.client === "object" && !Array.isArray(user.client)
        ? {
            id: user.client.id,
            name: user.client.name ?? "",
            companyName: user.client.companyName ?? user.client.company_name ?? user.client.company ?? "",
            email: user.client.email ?? "",
            phone: user.client.phone ?? "",
            city: user.client.city ?? "",
            address: user.client.address ?? user.client.city ?? "",
        }
        : null;

    const isActive = user.isActive !== undefined && user.isActive !== null
        ? user.isActive === true
        : (user.is_active !== undefined && user.is_active !== null ? user.is_active === true : false);

    return {
        id: user.id ?? null,
        email,
        name: (isClientUser({ rawRole }) && client?.name) ? client.name : name,
        firstName,
        lastName,
        isStaff: (user.isStaff ?? user.is_staff) === true,
        isSuperuser: (user.isSuperuser ?? user.is_superuser) === true,
        isActive,
        role: user.role ?? (rawRole || null),
        rawRole,
        founderSlot: parseFounderSlot(user),
        dateJoined: user.dateJoined ?? user.date_joined ?? null,
        lastLogin: user.lastLogin ?? user.last_login ?? null,
        restrictions: normalizeRestrictions(user.restrictions),
        client,
    };
}
