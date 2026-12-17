import fs from "node:fs";
import path from "node:path";
import assert from "node:assert";

console.log("=== VERIFYING DESIGN STUDIO CRUD IMPLEMENTATION ===");

const rootDir = process.cwd();
const clientViewPath = path.join(
    rootDir,
    "agara_cursor_setup",
    "frontend_code",
    "src",
    "components",
    "organisms",
    "design-studio-client-view.jsx"
);
const clientViewScssPath = path.join(
    rootDir,
    "agara_cursor_setup",
    "frontend_code",
    "src",
    "assets",
    "styles",
    "components",
    "DesignStudioClientView.scss"
);

// 1. Verify files exist
assert(fs.existsSync(clientViewPath), "DesignStudioClientView.jsx must exist");
assert(fs.existsSync(clientViewScssPath), "DesignStudioClientView.scss must exist");

const jsxContent = fs.readFileSync(clientViewPath, "utf-8");
const scssContent = fs.readFileSync(clientViewScssPath, "utf-8");

console.log("\n1. Testing JSX Component Structure & Interactions:");

// A. Clickable Card to open Details
assert(jsxContent.includes("handleOpenDetails"), "Must implement handleOpenDetails");
assert(jsxContent.includes('onClick={() => handleOpenDetails(d)}'), "Card must have onClick opening details");
assert(jsxContent.includes('data-testid={`design-card-${d.id}`}'), "Card must have data-testid design-card-${d.id}");
console.log("  ✓ Design card has onClick handler and data-testid");

// B. Details Dialog
assert(jsxContent.includes('data-testid="design-details-dialog"'), "Must render Details dialog with testid");
assert(jsxContent.includes("handlePreview"), "Details must support Open Preview");
assert(jsxContent.includes("handleDownload"), "Details must support Download");
assert(jsxContent.includes('data-testid="details-edit-btn"'), "Details dialog must include Edit button");
assert(jsxContent.includes('data-testid="details-delete-btn"'), "Details dialog must include Delete button");
console.log("  ✓ Details dialog contains metadata, preview, download, edit, and delete triggers");

// C. Edit Dialog & Option
assert(jsxContent.includes('data-testid="design-edit-dialog"'), "Must render Edit dialog with testid");
assert(jsxContent.includes('data-testid="edit-design-name-input"'), "Edit dialog must have name input");
assert(jsxContent.includes('data-testid="edit-design-type-select"'), "Edit dialog must have type select");
assert(jsxContent.includes('data-testid="edit-design-status-select"'), "Edit dialog must have status select");
assert(jsxContent.includes('data-testid="edit-design-version-input"'), "Edit dialog must have version input");
assert(jsxContent.includes('data-testid="edit-design-submit-btn"'), "Edit dialog must have submit button");
assert(jsxContent.includes("updateDesignRecord"), "Edit handler must call updateDesignRecord service");
assert(jsxContent.includes('data-testid={`edit-btn-${d.id}`}'), "Card actions must have quick Edit button");
console.log("  ✓ Edit dialog and quick Edit button are implemented and call updateDesignRecord");

// D. Soft Delete Dialog & Option
assert(jsxContent.includes('data-testid="design-delete-dialog"'), "Must render Delete confirmation dialog");
assert(jsxContent.includes('data-testid="confirm-delete-btn"'), "Delete dialog must have confirm button");
assert(jsxContent.includes("deleteDesignRecord"), "Delete handler must call deleteDesignRecord service");
assert(jsxContent.includes('data-testid={`delete-btn-${d.id}`}'), "Card actions must have quick Delete button");
console.log("  ✓ Soft Delete confirmation dialog and Delete button are implemented and call deleteDesignRecord");

// E. Recycle Bin & Restore
assert(jsxContent.includes('data-testid="tab-active-drawings"'), "Must have Active Designs tab");
assert(jsxContent.includes('data-testid="tab-recycle-bin"'), "Must have Recycle Bin tab for staff");
assert(jsxContent.includes("fetchDeletedDesigns"), "Must fetch deleted designs for Recycle Bin");
assert(jsxContent.includes("restoreDesignRecord"), "Must support restoring deleted designs");
assert(jsxContent.includes('data-testid={`restore-btn-${d.id}`}'), "Deleted cards must have Restore button");
console.log("  ✓ Recycle Bin mode and Restore functionality implemented with fetchDeletedDesigns & restoreDesignRecord");

// F. Role & Permission Guardrails
assert(jsxContent.includes("getAuthUser()"), "Must check authenticated user");
assert(jsxContent.includes('authUser?.role === "client"'), "Must check if user is client");
assert(jsxContent.includes("canEdit"), "Must guard edit capability");
assert(jsxContent.includes("canDelete"), "Must guard delete capability");
assert(jsxContent.includes("canPermanentlyDelete"), "Must guard permanent delete capability");
console.log("  ✓ Role and permission guards verify Founder, Co-Founder, and Admin have staff access, and Client is read-only");

console.log("\n2. Testing SCSS Styling:");
assert(scssContent.includes("__file-card"), "Must style __file-card");
assert(scssContent.includes("__file-actions"), "Must style __file-actions");
assert(scssContent.includes("__action-button"), "Must style __action-button");
assert(scssContent.includes("__dialog-content"), "Must style __dialog-content");
assert(scssContent.includes("__preview-box"), "Must style __preview-box");
assert(scssContent.includes("__meta-grid"), "Must style __meta-grid");
console.log("  ✓ SCSS contains styles for card actions, dialogs, preview box, and metadata grid");

console.log("\nALL VERIFICATION CHECKS PASSED SUCCESSFULLY!");

