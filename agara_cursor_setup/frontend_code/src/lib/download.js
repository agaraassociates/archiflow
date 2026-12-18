import { toast } from "sonner";

/**
 * Known file extensions for accurate detection.
 */
const KNOWN_EXTENSIONS = new Set([
    "pdf", "png", "jpg", "jpeg", "webp", "gif", "svg",
    "doc", "docx", "xls", "xlsx", "csv", "txt", "rtf",
    "dwg", "dxf", "skp", "rvt", "cad", "bim",
    "mp4", "mov", "webm",
    "zip", "rar", "7z", "tar", "gz",
]);

/**
 * MIME type to file extension mapping for content-type header inspection.
 */
const MIME_EXTENSION_MAP = {
    "application/pdf": "pdf",
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/svg+xml": "svg",
    "application/msword": "doc",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/vnd.ms-excel": "xls",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "text/csv": "csv",
    "text/plain": "txt",
    "application/dxf": "dxf",
    "application/acad": "dwg",
    "image/vnd.dwg": "dwg",
    "video/mp4": "mp4",
    "video/quicktime": "mov",
    "video/webm": "webm",
    "application/zip": "zip",
    "application/x-zip-compressed": "zip",
};

export function isValidAssetUrl(rawUrl) {
    if (!rawUrl || typeof rawUrl !== "string") return false;
    const trimmed = rawUrl.trim();
    if (!trimmed) return false;
    if (trimmed.startsWith("/") && !trimmed.startsWith("//")) {
        return true;
    }
    try {
        const parsed = new URL(trimmed);
        return parsed.protocol === "http:" || parsed.protocol === "https:" || parsed.protocol === "blob:";
    } catch {
        return false;
    }
}

/**
 * Checks if a string ends with a valid file extension (e.g., .pdf, .docx, .dwg).
 */
export function hasFileExtension(name) {
    if (!name || typeof name !== "string") return false;
    const match = name.trim().match(/\.([a-zA-Z0-9]{2,8})$/);
    if (!match) return false;
    const ext = match[1].toLowerCase();
    return KNOWN_EXTENSIONS.has(ext) || /^[a-z0-9]{2,5}$/.test(ext);
}

/**
 * Resolves the final download filename, preserving the original filename
 * and ensuring a proper file extension.
 *
 * @param {object} doc - Document object
 * @param {string} fallback - Fallback base name if doc has no title
 * @returns {string} Download filename with extension
 */
export function resolveDownloadFilename(doc, fallback = "document") {
    if (!doc) return fallback;

    const baseName = (doc.name || "").trim();
    const original = (doc.originalFilename || doc.original_filename || "").trim();
    const url = (doc.fileUrl || doc.secureUrl || doc.thumbnail || "").trim();

    // 1. If baseName already has a valid file extension, use it directly
    if (baseName && hasFileExtension(baseName)) {
        return baseName;
    }

    // 2. Extract extension from originalFilename if available
    let ext = "";
    if (original && hasFileExtension(original)) {
        const match = original.match(/\.([a-zA-Z0-9]{2,8})$/);
        if (match) {
            ext = match[1].toLowerCase();
        }
    }

    // 3. Extract extension from file URL path if not found yet
    if (!ext && url) {
        try {
            const cleanUrl = url.split("?")[0].split("#")[0];
            const urlBasename = cleanUrl.substring(cleanUrl.lastIndexOf("/") + 1);
            const match = urlBasename.match(/\.([a-zA-Z0-9]{2,8})$/);
            if (match) {
                const candidate = match[1].toLowerCase();
                if (KNOWN_EXTENSIONS.has(candidate) || /^[a-z0-9]{2,5}$/.test(candidate)) {
                    ext = candidate;
                }
            }
        } catch {
            // ignore URL parsing failures
        }
    }

    // 4. Combine baseName and extension if extension was found
    if (baseName) {
        return ext ? `${baseName}.${ext}` : baseName;
    }

    // 5. If no baseName, use originalFilename
    if (original) {
        return original;
    }

    // 6. Fallback
    return ext ? `${fallback}.${ext}` : fallback;
}

/**
 * Downloads a document file while preserving filename and extension.
 * Provides explicit user feedback for missing files, network errors, and successful downloads.
 *
 * @param {object} doc - The document object containing fileUrl and name
 * @returns {Promise<boolean>} True if download succeeded/opened, false otherwise
 */
export async function downloadDocumentFile(doc, options = {}) {
    const label = options?.fallbackName || "document";
    if (!doc) {
        toast.error(`Download failed: No ${label} provided.`);
        return false;
    }

    const url = doc.fileUrl || doc.secureUrl || doc.thumbnail;
    if (!url || typeof url !== "string" || !url.trim()) {
        toast.error(`Download failed: File is not available for "${doc.name || `this ${label}`}".`);
        return false;
    }

    const trimmedUrl = url.trim();
    if (!isValidAssetUrl(trimmedUrl)) {
        toast.error(`Download failed: Invalid file URL for "${doc.name || label}".`);
        return false;
    }

    let filename = resolveDownloadFilename(doc, label);

    try {
        // Fetch file as blob so precise filename & extension are preserved and HTTP/network errors surface cleanly
        const response = await fetch(trimmedUrl, { mode: "cors" });
        if (!response.ok) {
            toast.error(
                `Download failed (${response.status}): Could not retrieve file for "${doc.name || label}".`
            );
            return false;
        }

        // If filename still lacks extension, infer from content-type header
        if (!hasFileExtension(filename)) {
            const contentType = (response.headers.get("content-type") || "")
                .split(";")[0]
                .trim()
                .toLowerCase();
            const inferredExt = MIME_EXTENSION_MAP[contentType];
            if (inferredExt) {
                filename = `${filename}.${inferredExt}`;
            }
        }

        const blob = await response.blob();
        const blobUrl = window.URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = blobUrl;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        window.URL.revokeObjectURL(blobUrl);

        toast.success(`Downloading "${filename}"...`);
        return true;
    } catch (err) {
        toast.error(
            `Download failed for "${doc.name || label}": ${err?.message || "Unable to download file."}`
        );
        return false;
    }
}

