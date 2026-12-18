import { clients as seedClients } from "@/lib/mock/clients-seed";
let clients = [...seedClients];
let deletedClients = [];

function slugify(name) {
    return name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "");
}
function generateClientId(name) {
    const base = `client-${slugify(name)}`;
    let id = base;
    let counter = 1;
    while (clients.some((c) => c.id === id)) {
        id = `${base}-${counter++}`;
    }
    return id;
}
export function setStoreClients(newClients) {
    if (Array.isArray(newClients)) {
        clients = [...newClients];
    }
}
export function getOfflineSeedClients() {
    return [...seedClients];
}
export function getAllClients() {
    return clients;
}
export function getDeletedClientsFromStore() {
    return deletedClients;
}
export function setDeletedClientsInStore(list) {
    deletedClients = Array.isArray(list) ? [...list] : [];
}
export function deleteClientFromStore(id) {
    const existing = clients.find((c) => String(c.id) === String(id));
    if (existing) {
        deletedClients = [
            {
                ...existing,
                isDeleted: true,
                deletedAt: new Date().toISOString().slice(0, 10),
            },
            ...deletedClients.filter((c) => String(c.id) !== String(id)),
        ];
    }
    clients = clients.filter((c) => String(c.id) !== String(id));
    return true;
}
export function restoreClientInStore(id, restoredClientData = null) {
    const fromDeleted = deletedClients.find((c) => String(c.id) === String(id));
    deletedClients = deletedClients.filter((c) => String(c.id) !== String(id));

    const restored = restoredClientData
        ? { ...restoredClientData, isDeleted: false, deletedAt: null }
        : fromDeleted
            ? { ...fromDeleted, isDeleted: false, deletedAt: null }
            : null;

    if (restored) {
        clients = [restored, ...clients.filter((c) => String(c.id) !== String(id))];
    }
    return restored;
}

export function permanentDeleteClientFromStore(id) {
    deletedClients = deletedClients.filter((c) => String(c.id) !== String(id));
    clients = clients.filter((c) => String(c.id) !== String(id));
    return true;
}

export function addClientToStore(client) {
    if (!client) return;
    clients = [client, ...clients.filter((c) => String(c.id) !== String(client.id))];
}

export function updateClientInStore(client) {
    if (!client) return;
    clients = clients.map((c) => String(c.id) === String(client.id) ? { ...c, ...client } : c);
}

export function getClientById(id) {
    return clients.find((c) => String(c.id) === String(id));
}
export function createClient(name, city = "") {
    const trimmed = name.trim();
    const existing = clients.find((c) => c.name.toLowerCase() === trimmed.toLowerCase());
    if (existing)
        return existing;
    const client = {
        id: generateClientId(trimmed),
        name: trimmed,
        email: "",
        phone: "",
        city,
        type: "Residential",
        projectCount: 0,
        activeProjects: 0,
        totalRevenue: 0,
        lastContact: new Date().toISOString().split("T")[0],
    };
    clients = [client, ...clients];
    return client;
}
export function incrementClientProjectStats(clientId) {
    clients = clients.map((c) => String(c.id) === String(clientId)
        ? {
            ...c,
            projectCount: (c.projectCount ?? 0) + 1,
            activeProjects: (c.activeProjects ?? 0) + 1,
            lastContact: new Date().toISOString().split("T")[0],
        }
        : c);
}
