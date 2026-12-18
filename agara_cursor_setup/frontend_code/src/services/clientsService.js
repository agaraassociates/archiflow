import {
    getClients,
    getDeletedClients,
    createClient,
    updateClient,
    deleteClient,
    restoreClient,
    permanentDeleteClient,
    createClientAccount,
    activateClientAccount,
    deactivateClientAccount,
    getClientCommunications,
    createClientCommunication,
    isNetworkError,
} from "@/lib/api";
import { mapApiClient } from "@/lib/api/mappers/clients";
import {
    getAllClients,
    setStoreClients,
    addClientToStore,
    updateClientInStore,
    getDeletedClientsFromStore,
    setDeletedClientsInStore,
    deleteClientFromStore,
    restoreClientInStore,
    permanentDeleteClientFromStore,
} from "@/lib/store/client-store";

/**
 * Loads active clients from backend API with offline store fallback on network failure.
 */
export async function fetchClients(params = {}) {
    try {
        const raw = await getClients(params);
        const list = Array.isArray(raw) ? raw : raw?.data ?? raw?.results ?? [];
        if (Array.isArray(list)) {
            setStoreClients(list);
            return list;
        }
        return [];
    } catch (err) {
        if (isNetworkError(err)) {
            return getAllClients();
        }
        throw err;
    }
}

/**
 * Loads deleted clients (Recycle Bin) from backend API.
 */
export async function fetchDeletedClients(params = {}) {
    try {
        const raw = await getDeletedClients(params);
        const list = Array.isArray(raw) ? raw : raw?.data ?? raw?.results ?? [];
        if (Array.isArray(list)) {
            setDeletedClientsInStore(list);
            return list;
        }
        return [];
    } catch (err) {
        if (isNetworkError(err)) {
            return getDeletedClientsFromStore();
        }
        throw err;
    }
}

/**
 * Soft deletes a client via DELETE /api/clients/<id>/.
 * Synchronizes the local store only after confirmed backend success.
 * Network errors and HTTP errors (400 when projects exist, 401, 403, 404, 500) are thrown so callers
 * keep visible items intact and display appropriate error feedback.
 */
export async function deleteClientRecord(id) {
    const res = await deleteClient(id);
    deleteClientFromStore(id);
    return res;
}

/**
 * Restores a soft-deleted client via POST /api/clients/<id>/restore/.
 * Synchronizes the local store only after confirmed backend success.
 */
export async function restoreClientRecord(id) {
    const res = await restoreClient(id);
    if (res?.id || res?.data?.id || res?.success) {
        const clientData = res?.data ?? res;
        restoreClientInStore(id, clientData);
    }
    return res;
}

/**
 * Permanently deletes a soft-deleted client via DELETE /api/clients/<id>/permanent/.
 * Synchronizes the local store only after confirmed backend success.
 */
export async function permanentDeleteClientRecord(id) {
    const res = await permanentDeleteClient(id);
    permanentDeleteClientFromStore(id);
    return res;
}

/**
 * Creates a new client via POST /api/clients/.
 * Synchronizes the local store after confirmed backend success.
 */
export async function createClientRecord(payload) {
    const res = await createClient(payload);
    const clientData = res?.data ?? res;
    if (clientData?.id) {
        addClientToStore(clientData);
    }
    return res;
}

/**
 * Updates an existing client via PATCH /api/clients/<id>/.
 * Synchronizes the local store after confirmed backend success.
 */
export async function updateClientRecord(id, payload) {
    const res = await updateClient(id, payload);
    const clientData = res?.data ?? res;
    if (clientData?.id) {
        updateClientInStore(clientData);
    }
    return res;
}

export async function fetchClientCommunications(clientId, params = {}) {
    return getClientCommunications(clientId, params);
}

export async function logClientCommunication(clientId, payload) {
    return createClientCommunication(clientId, payload);
}

/**
 * Creates a login account for an existing client via POST /api/clients/<id>/account/.
 * Synchronizes the local store with updated account flags.
 */
export async function createClientAccountRecord(id, payload) {
    const res = await createClientAccount(id, payload);
    const clientData = res?.client ? mapApiClient(res.client) : null;
    if (clientData?.id) {
        updateClientInStore(clientData);
    }
    return res;
}

/**
 * Activates a client's login account via POST /api/clients/<id>/account/activate/.
 * Synchronizes the local store with updated account flags.
 */
export async function activateClientAccountRecord(id) {
    const res = await activateClientAccount(id);
    const clientData = res?.client ? mapApiClient(res.client) : null;
    if (clientData?.id) {
        updateClientInStore(clientData);
    }
    return res;
}

/**
 * Deactivates a client's login account via POST /api/clients/<id>/account/deactivate/.
 * Synchronizes the local store with updated account flags.
 */
export async function deactivateClientAccountRecord(id) {
    const res = await deactivateClientAccount(id);
    const clientData = res?.client ? mapApiClient(res.client) : null;
    if (clientData?.id) {
        updateClientInStore(clientData);
    }
    return res;
}

export {
    createClient,
    updateClient,
    deleteClient,
    restoreClient,
    permanentDeleteClient,
    createClientAccount,
    activateClientAccount,
    deactivateClientAccount,
    getClientCommunications,
    createClientCommunication,
};
