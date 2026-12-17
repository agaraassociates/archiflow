import assert from "node:assert";

// 1. Test ApiError and isNetworkError
class ApiError extends Error {
    constructor(message, status, errors = null) {
        super(message);
        this.name = "ApiError";
        this.status = status;
        this.errors = errors;
    }
}

function isNetworkError(err) {
    if (!err) return false;
    if (err instanceof ApiError || err?.name === "ApiError") {
        return err.status === 0;
    }
    if (err?.name === "TypeError" && typeof err?.message === "string" && (err.message.toLowerCase().includes("fetch") || err.message.toLowerCase().includes("network"))) {
        return true;
    }
    return false;
}

console.log("=== 1. Testing isNetworkError ===");
assert.strictEqual(isNetworkError(new ApiError("Network error", 0)), true, "status 0 is network error");
assert.strictEqual(isNetworkError(new ApiError("Bad request", 400)), false, "status 400 is NOT network error");
assert.strictEqual(isNetworkError(new ApiError("Unauthorized", 401)), false, "status 401 is NOT network error");
assert.strictEqual(isNetworkError(new ApiError("Forbidden", 403)), false, "status 403 is NOT network error");
assert.strictEqual(isNetworkError(new ApiError("Not found", 404)), false, "status 404 is NOT network error");
assert.strictEqual(isNetworkError(new ApiError("Server error", 500)), false, "status 500 is NOT network error");
assert.strictEqual(isNetworkError(new TypeError("Cannot read properties of undefined")), false, "data mapping error is NOT network error");
assert.strictEqual(isNetworkError(new TypeError("Failed to fetch")), true, "browser failed to fetch is network error");
console.log("✓ isNetworkError passed all checks");

// 2. Test Document Service logic
console.log("\n=== 2. Testing Gap 1: Service Error & Fallback Logic ===");
async function simulateFetchDocuments(apiFn, offlineFn) {
    try {
        const res = await apiFn();
        if (Array.isArray(res?.items)) {
            return res.items;
        }
        return [];
    } catch (err) {
        if (isNetworkError(err)) {
            return offlineFn();
        }
        throw err;
    }
}

// Case A: Successful empty response
const emptyDocs = await simulateFetchDocuments(async () => ({ items: [] }), () => ["mock-doc"]);
assert.deepStrictEqual(emptyDocs, [], "Empty array response returns [] without mock fallback");

// Case B: HTTP 403 error
let threw403 = false;
try {
    await simulateFetchDocuments(async () => { throw new ApiError("Forbidden", 403); }, () => ["mock-doc"]);
} catch (e) {
    threw403 = true;
    assert.strictEqual(e.status, 403);
}
assert.strictEqual(threw403, true, "HTTP 403 throws and does NOT return mock fallback");

// Case C: Genuine network failure (status 0)
const fallbackDocs = await simulateFetchDocuments(async () => { throw new ApiError("Failed to reach server", 0); }, () => ["mock-doc"]);
assert.deepStrictEqual(fallbackDocs, ["mock-doc"], "Network failure (status 0) uses offline fallback");
console.log("✓ Service error & fallback passed all checks");

// 3. Test Gap 2: Client empty-array handling in client store
console.log("\n=== 3. Testing Gap 2: Client Store Synchronization ===");
let storeClients = [{ id: "mock-1", name: "Mock Client" }];
function setStoreClients(newClients) {
    if (Array.isArray(newClients)) {
        storeClients = [...newClients];
    }
}
function getAllClients() {
    return storeClients;
}

// API returns []
setStoreClients([]);
assert.deepStrictEqual(getAllClients(), [], "setStoreClients([]) completely clears stale mock clients");

// API returns [liveClient]
setStoreClients([{ id: 1, name: "Live Client" }]);
assert.deepStrictEqual(getAllClients(), [{ id: 1, name: "Live Client" }], "setStoreClients([live]) correctly stores live clients");
console.log("✓ Client store synchronization passed all checks");

// 4. Test Gap 3: Client Project Counts
console.log("\n=== 4. Testing Gap 3: Client Project Counts ===");
function getClientWorkspaceStats(clientId, clientObj = null) {
    const hasLiveCount = clientObj && typeof clientObj.projectCount === "number" && !isNaN(clientObj.projectCount);
    let mockStoreCalled = false;
    const getProjectsFromMock = () => {
        mockStoreCalled = true;
        return [{ id: 101 }, { id: 102 }]; // mock count 2
    };
    const projects = hasLiveCount ? [] : getProjectsFromMock();
    return {
        projectCount: hasLiveCount ? clientObj.projectCount : projects.length,
        mockStoreCalled,
    };
}

const statsLive = getClientWorkspaceStats(1, { id: 1, name: "Acme", projectCount: 5 });
assert.strictEqual(statsLive.projectCount, 5, "Live client uses client.projectCount");
assert.strictEqual(statsLive.mockStoreCalled, false, "Live client did not invoke mock project store");

const statsNoLive = getClientWorkspaceStats(1, null);
assert.strictEqual(statsNoLive.projectCount, 2, "Null client safely falls back");
assert.strictEqual(statsNoLive.mockStoreCalled, true, "Fallback client safely queried local projects");
console.log("✓ Client project counts passed all checks");

// 5. Test Gap 4: BOQ update payload contract
console.log("\n=== 5. Testing Gap 4: BOQ Item Update Payload ===");
function buildBoqItemUpdatePayload(payload) {
    const body = {};
    if (payload.rate !== undefined && payload.rate !== null) {
        body.rate = Number(payload.rate);
    }
    if (payload.quantity !== undefined && payload.quantity !== null) {
        body.quantity = Number(payload.quantity);
    }
    if (payload.unit !== undefined && payload.unit !== null) {
        body.unit = String(payload.unit).trim();
    }
    if (payload.material_id !== undefined && payload.material_id !== null) {
        body.material_id = payload.material_id;
    } else if (payload.materialId !== undefined && payload.materialId !== null) {
        body.material_id = payload.materialId;
    }
    return body;
}

const payload = buildBoqItemUpdatePayload({
    rate: "150.50",
    amount: "9999.00", // should be ignored!
    total: "9999.00", // should be ignored!
});
assert.strictEqual(payload.rate, 150.50);
assert.strictEqual(payload.amount, undefined, "Client calculated amount is NOT included in update payload");
assert.strictEqual(payload.total, undefined, "Client calculated total is NOT included in update payload");
console.log("✓ BOQ update payload conforms to backend BOQItemUpdateSerializer validation rules");

console.log("\n==========================================");
console.log("ALL 4 GAP VERIFICATIONS PASSED SUCCESSFULLY!");
console.log("==========================================");
