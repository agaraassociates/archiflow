"""
Cloudinary upload/delete helpers for Agara Architect.

Vendor-specific logic lives here; business apps call these functions from services.
"""
from pathlib import Path

from integrations.cloudinary.config import get_cloudinary_config

MAX_DESIGN_FILE_SIZE_BYTES = 524_288_000  # 500 MB (500 MiB = 500 * 1024 * 1024 bytes)
MAX_DOCUMENT_FILE_SIZE_BYTES = 524_288_000  # 500 MB (500 MiB = 500 * 1024 * 1024 bytes)

ALLOWED_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
    "application/pdf",
    "application/zip",
    "application/x-zip-compressed",
    "application/octet-stream",
}

ALLOWED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".gif",
    ".pdf",
    ".zip",
    ".dwg",
    ".dxf",
    ".skp",
    ".rvt",
    ".cad",
}

DOCUMENT_ALLOWED_CONTENT_TYPES = ALLOWED_CONTENT_TYPES | {
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "text/plain",
}

DOCUMENT_ALLOWED_EXTENSIONS = ALLOWED_EXTENSIONS | {
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".txt",
}


class CloudinaryNotConfiguredError(Exception):
    def __init__(self, message="Cloudinary upload is not enabled."):
        self.message = message
        super().__init__(self.message)


class CloudinaryUploadError(Exception):
    def __init__(self, message="Cloudinary upload failed."):
        self.message = message
        super().__init__(self.message)


class CloudinaryDeleteError(Exception):
    def __init__(self, message="Cloudinary delete failed."):
        self.message = message
        super().__init__(self.message)


class InvalidUploadFileError(Exception):
    def __init__(self, message="Invalid upload file."):
        self.message = message
        super().__init__(self.message)


def validate_upload_file(uploaded_file, *, max_size_bytes=MAX_DESIGN_FILE_SIZE_BYTES, allowed_content_types=None, allowed_extensions=None):
    """Validate uploaded file type and size before Cloudinary upload."""
    if uploaded_file is None:
        raise InvalidUploadFileError("File is required.")

    allowed_content_types = allowed_content_types or ALLOWED_CONTENT_TYPES
    allowed_extensions = allowed_extensions or ALLOWED_EXTENSIONS

    file_size = getattr(uploaded_file, "size", None)
    if file_size is None or file_size <= 0:
        raise InvalidUploadFileError("Uploaded file is empty.")
    if file_size > max_size_bytes:
        raise InvalidUploadFileError("Uploaded file exceeds the maximum allowed size of 500 MB.")

    content_type = (getattr(uploaded_file, "content_type", "") or "").lower()
    extension = Path(getattr(uploaded_file, "name", "")).suffix.lower()

    if content_type not in allowed_content_types and extension not in allowed_extensions:
        raise InvalidUploadFileError("Unsupported file type.")

    if content_type == "application/octet-stream" and extension not in allowed_extensions:
        raise InvalidUploadFileError("Unsupported file type.")


def validate_document_upload_file(uploaded_file):
    """Validate document uploads with document-specific type rules."""
    validate_upload_file(
        uploaded_file,
        max_size_bytes=MAX_DOCUMENT_FILE_SIZE_BYTES,
        allowed_content_types=DOCUMENT_ALLOWED_CONTENT_TYPES,
        allowed_extensions=DOCUMENT_ALLOWED_EXTENSIONS,
    )


def _configure_cloudinary():
    config = get_cloudinary_config()
    if not config["enabled"]:
        raise CloudinaryNotConfiguredError()

    import cloudinary

    cloudinary.config(
        cloud_name=config["cloud_name"],
        api_key=config["api_key"],
        api_secret=config["api_secret"],
        secure=True,
    )
    return cloudinary


def _upload_to_cloudinary(*, file, folder, delivery_type="upload"):
    cloudinary = _configure_cloudinary()
    import cloudinary.uploader

    try:
        file_size = getattr(file, "size", 0)
        # Use chunked upload_large for files > 20 MB to stream large uploads up to 500 MB without exceeding single upload limits
        if file_size > 20_000_000:
            result = cloudinary.uploader.upload_large(
                file,
                folder=folder,
                resource_type="auto",
                type=delivery_type,
                chunk_size=20_000_000,
                filename=getattr(file, "name", "file"),
            )
        else:
            result = cloudinary.uploader.upload(
                file,
                folder=folder,
                resource_type="auto",
                type=delivery_type,
            )
    except Exception as exc:
        raise CloudinaryUploadError("Cloudinary upload failed.") from exc

    return {
        "cloudinary_public_id": result["public_id"],
        "secure_url": result["secure_url"],
        "delivery_type": result.get("type", delivery_type),
        "resource_type": result.get("resource_type", "raw"),
        "original_filename": getattr(file, "name", ""),
        "file_type": (getattr(file, "content_type", "") or "").lower(),
        "file_size": result.get("bytes", getattr(file, "size", 0)),
    }


def upload_file(*, file, folder="designs"):
    """Upload a design file to Cloudinary and return normalized metadata."""
    validate_upload_file(file)
    return _upload_to_cloudinary(file=file, folder=folder, delivery_type="upload")


def upload_document_file(*, file, folder="documents", delivery_type="authenticated"):
    """Upload a document file to Cloudinary and return normalized metadata."""
    validate_document_upload_file(file)
    return _upload_to_cloudinary(file=file, folder=folder, delivery_type=delivery_type)


def upload_pdf_buffer(*, buffer, filename, folder="quotations"):
    """Upload a generated PDF buffer to Cloudinary."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    content = buffer.read()
    if not content:
        raise InvalidUploadFileError("Uploaded file is empty.")

    uploaded = SimpleUploadedFile(filename, content, content_type="application/pdf")
    validate_document_upload_file(uploaded)
    return _upload_to_cloudinary(file=uploaded, folder=folder, delivery_type="upload")


def delete_file(*, public_id, resource_type="raw", delivery_type="upload", invalidate=False):
    """Delete a file from Cloudinary by public ID."""
    if not public_id:
        return False

    cloudinary = _configure_cloudinary()
    import cloudinary.uploader

    try:
        response = cloudinary.uploader.destroy(
            public_id,
            resource_type=resource_type,
            type=delivery_type,
            invalidate=invalidate,
        )
    except Exception as exc:
        raise CloudinaryDeleteError("Cloudinary delete failed.") from exc

    if not isinstance(response, dict):
        raise CloudinaryDeleteError("Cloudinary delete failed with unexpected response payload.")

    result = response.get("result")
    if result in ("ok", "not found"):
        return True

    raise CloudinaryDeleteError(f"Cloudinary delete failed with unexpected result: {result!r}.")


def check_file_exists(*, public_id, resource_type="raw", delivery_type="upload"):
    """
    Check if a file asset exists in Cloudinary.

    Returns a dict with:
      - available: bool (True if confirmed or unverified, False ONLY if confirmed missing/empty)
      - status: 'available' | 'missing' | 'unverified'
      - detail: human-readable explanation
      - confirmed_missing: bool (True only if the asset was explicitly confirmed absent by Cloudinary)
    """
    if not public_id:
        return {
            "available": False,
            "status": "missing",
            "detail": "No Cloudinary public ID associated with this document.",
            "confirmed_missing": True,
        }

    try:
        _configure_cloudinary()
    except CloudinaryNotConfiguredError:
        return {
            "available": True,
            "status": "unverified",
            "detail": "Cloudinary is not configured or disabled; remote asset availability could not be verified.",
            "confirmed_missing": False,
        }

    import cloudinary.api
    import cloudinary.exceptions

    try:
        cloudinary.api.resource(public_id, resource_type=resource_type, type=delivery_type)
        return {
            "available": True,
            "status": "available",
            "detail": "Asset confirmed available in Cloudinary.",
            "confirmed_missing": False,
        }
    except cloudinary.exceptions.NotFound:
        return {
            "available": False,
            "status": "missing",
            "detail": "Asset was not found in Cloudinary (permanently deleted or never existed).",
            "confirmed_missing": True,
        }
    except Exception as exc:
        # Transient network issues, rate limits, or auth glitches:
        # DO NOT falsely mark as missing if availability could not be checked!
        return {
            "available": True,
            "status": "unverified",
            "detail": f"Could not verify Cloudinary asset: {str(exc)}",
            "confirmed_missing": False,
        }


def generate_expiring_document_url(
    *,
    public_id,
    resource_type="raw",
    delivery_type="authenticated",
    original_filename="",
    ttl_seconds=1800,
):
    """
    Generate an expiring signed Cloudinary delivery URL for an authenticated asset.
    Uses Cloudinary SDK private_download_url for time-limited access.
    Default TTL: 1800 seconds (30 minutes).

    Returns None safely when required metadata is missing or Cloudinary is not configured.
    """
    if not public_id:
        return None

    config = get_cloudinary_config()
    if not config.get("enabled"):
        return None

    api_secret = config.get("api_secret", "")
    api_key = config.get("api_key", "")
    cloud_name = config.get("cloud_name", "")
    if not api_secret or not cloud_name or not api_key:
        return None

    try:
        _configure_cloudinary()
    except Exception:
        return None

    import time
    from pathlib import Path
    import cloudinary.utils

    format_opt = None
    if original_filename:
        ext = Path(original_filename).suffix.lstrip(".")
        if ext and not Path(public_id).suffix:
            format_opt = ext

    expires_at = int(time.time()) + int(ttl_seconds)

    try:
        url = cloudinary.utils.private_download_url(
            public_id,
            format_opt,
            resource_type=resource_type or "raw",
            type=delivery_type or "authenticated",
            expires_at=expires_at,
            attachment=False,
            api_key=api_key,
            api_secret=api_secret,
            cloud_name=cloud_name,
        )
        return url
    except Exception:
        return None
