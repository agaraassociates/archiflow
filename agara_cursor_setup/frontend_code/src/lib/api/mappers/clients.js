export function mapApiClient(apiClient) {
    if (!apiClient) return null;
    const isDeleted = Boolean(apiClient.isDeleted ?? apiClient.is_deleted ?? false);
    let deletedAt = apiClient.deletedAt ?? apiClient.deleted_at ?? null;
    if (deletedAt && typeof deletedAt === "string" && deletedAt.includes("T")) {
        deletedAt = deletedAt.slice(0, 10);
    }
    const deletedBy = apiClient.deletedBy || apiClient.deleted_by || "";

    const hasAccount = Boolean(apiClient.hasAccount ?? apiClient.has_account ?? false);
    const userId = apiClient.userId ?? apiClient.user_id ?? null;
    const userEmail = apiClient.userEmail ?? apiClient.user_email ?? null;
    const isAccountActive = apiClient.isAccountActive !== undefined
        ? Boolean(apiClient.isAccountActive)
        : (apiClient.is_account_active !== undefined ? Boolean(apiClient.is_account_active) : false);

    return {
        id: apiClient.id,
        name: apiClient.name ?? "",
        email: apiClient.email ?? "",
        phone: apiClient.phone ?? "",
        company: apiClient.company ?? "",
        gstin: apiClient.gstin ?? "",
        city: apiClient.city ?? "",
        type: apiClient.type ?? "Residential",
        notes: apiClient.notes ?? "",
        projectCount: Number(apiClient.projectCount ?? apiClient.project_count ?? 0),
        activeProjects: Number(apiClient.activeProjects ?? apiClient.active_projects ?? 0),
        totalRevenue: Number(apiClient.totalRevenue ?? apiClient.total_revenue ?? 0),
        lastContact: apiClient.lastContact ?? apiClient.last_contact ?? "—",
        createdAt: apiClient.createdAt ?? apiClient.created_at ?? "",
        updatedAt: apiClient.updatedAt ?? apiClient.updated_at ?? "",
        isDeleted,
        deletedAt,
        deletedBy,
        hasAccount,
        userId,
        userEmail,
        isAccountActive,
    };
}

export function mapApiClients(data) {
    const list = Array.isArray(data)
        ? data
        : Array.isArray(data?.data)
            ? data.data
            : Array.isArray(data?.results)
                ? data.results
                : [];
    return list.map(mapApiClient).filter(Boolean);
}

export function mapClientToApi(payload) {
    if (!payload) return {};
    const body = {};
    if (payload.name !== undefined) body.name = String(payload.name).trim();
    if (payload.email !== undefined) body.email = String(payload.email).trim();
    if (payload.phone !== undefined) body.phone = String(payload.phone).trim();
    if (payload.company !== undefined) body.company = String(payload.company).trim();
    if (payload.gstin !== undefined) body.gstin = String(payload.gstin).trim();
    if (payload.city !== undefined) body.city = String(payload.city).trim();
    if (payload.type !== undefined) body.type = String(payload.type).trim();
    if (payload.notes !== undefined) body.notes = String(payload.notes).trim();
    if (payload.account !== undefined) body.account = payload.account;
    if (payload.password !== undefined) body.password = payload.password;
    if (payload.createAccount !== undefined) body.createAccount = payload.createAccount;
    if (payload.accountEmail !== undefined) body.accountEmail = payload.accountEmail;
    return body;
}
