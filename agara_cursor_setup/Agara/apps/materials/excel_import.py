import base64
import json
import uuid
import zlib
from decimal import Decimal, InvalidOperation
from io import BytesIO
from zipfile import BadZipFile

from django.core.cache import cache
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException

IMPORT_TEMPLATE_HEADERS = ("category", "subcategory", "name", "unit", "rate", "supplier")
REQUIRED_IMPORT_HEADERS = ("category", "subcategory", "name", "unit", "rate")
MAX_IMPORT_FILE_BYTES = 5 * 1024 * 1024
MAX_IMPORT_ROWS = 2000
MAX_RATE_VALUE = Decimal("9999999999.99")
MIN_RATE_VALUE = Decimal("0.00")
IMPORT_TOKEN_TTL_SECONDS = 1800
_SIGNER_SALT = "archiflow-materials-excel-import-v1"


class MaterialImportError(Exception):
    def __init__(self, errors, status_code=400):
        self.errors = errors
        self.status_code = status_code
        if isinstance(errors, dict):
            first_key = next(iter(errors), None)
            first_val = errors[first_key] if first_key is not None else None
            if isinstance(first_val, list) and first_val:
                self.message = str(first_val[0])
            elif first_val:
                self.message = str(first_val)
            else:
                self.message = "Material import validation failed."
        else:
            self.message = str(errors)
        super().__init__(self.message)


def build_materials_template_bytes():
    """Create the canonical .xlsx template with headers and one clearly identified example row."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Materials"
    sheet.append(list(IMPORT_TEMPLATE_HEADERS))
    sheet.append([
        "Interior Materials",
        "Flooring Tiles",
        "Example - Vitrified Tile 600x600mm",
        "sqft",
        "95.00",
        "Kajaria Ceramics",
    ])
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    buffer.seek(0)
    return buffer


def _clean_text(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    return str(value).strip()


def validate_and_parse_rate(raw_value):
    """Validate manual rate strictly against Decimal(max_digits=12, decimal_places=2) >= 0."""
    if raw_value is None:
        return None, "Rate is required."
    if isinstance(raw_value, bool):
        return None, "Rate must be a valid non-negative number."

    if isinstance(raw_value, (int, Decimal)):
        candidate = Decimal(raw_value)
    elif isinstance(raw_value, float):
        text_val = repr(raw_value)
        try:
            candidate = Decimal(text_val)
        except InvalidOperation:
            return None, "Rate must be a valid decimal number."
    else:
        text_val = str(raw_value).strip()
        if not text_val:
            return None, "Rate is required."
        try:
            candidate = Decimal(text_val)
        except InvalidOperation:
            return None, "Rate must be a valid decimal number."

    if not candidate.is_finite():
        return None, "Rate must be a finite decimal number."
    if candidate < MIN_RATE_VALUE:
        return None, "Rate must be zero or greater."

    quantized = candidate.quantize(Decimal("0.01"))
    if candidate != quantized:
        return None, "Rate cannot have more than 2 decimal places."
    if quantized > MAX_RATE_VALUE:
        return None, f"Rate exceeds maximum supported value ({MAX_RATE_VALUE})."

    return quantized, None


def parse_uploaded_materials_xlsx(uploaded_file):
    """
    Safely validate file constraints and parse rows from an uploaded .xlsx workbook.
    Does not touch the database.
    """
    if uploaded_file is None:
        raise MaterialImportError({"file": ["An Excel (.xlsx) file is required."]})

    filename = getattr(uploaded_file, "name", "") or ""
    if not filename.lower().endswith(".xlsx"):
        raise MaterialImportError({"file": ["Only .xlsx files are supported."]})

    file_size = getattr(uploaded_file, "size", None)
    if file_size is not None:
        if file_size <= 0:
            raise MaterialImportError({"file": ["The uploaded Excel file is empty."]})
        if file_size > MAX_IMPORT_FILE_BYTES:
            raise MaterialImportError({"file": ["Excel file exceeds the 5 MB size limit."]})

    raw_bytes = uploaded_file.read()
    if hasattr(uploaded_file, "seek"):
        try:
            uploaded_file.seek(0)
        except Exception:
            pass

    if not raw_bytes:
        raise MaterialImportError({"file": ["The uploaded Excel file is empty."]})
    if len(raw_bytes) > MAX_IMPORT_FILE_BYTES:
        raise MaterialImportError({"file": ["Excel file exceeds the 5 MB size limit."]})
    if not raw_bytes.startswith(b"PK"):
        raise MaterialImportError({"file": ["Invalid .xlsx file format."]})

    try:
        workbook = load_workbook(BytesIO(raw_bytes), read_only=True, data_only=True)
    except (InvalidFileException, BadZipFile, KeyError, OSError, ValueError, TypeError) as exc:
        raise MaterialImportError({"file": ["Unable to read the uploaded .xlsx workbook."]}) from exc

    try:
        if not workbook.worksheets:
            raise MaterialImportError({"file": ["Workbook contains no worksheets."]})
        sheet = workbook.worksheets[0]
        row_iter = sheet.iter_rows(values_only=True)
        try:
            header_row = next(row_iter)
        except StopIteration as exc:
            raise MaterialImportError({"file": ["Workbook is empty; missing header row."]}) from exc

        normalized_headers = [_clean_text(cell).lower() for cell in header_row]
        while normalized_headers and normalized_headers[-1] == "":
            normalized_headers.pop()

        header_index = {}
        unknown_headers = []
        duplicate_headers = []
        allowed_set = set(IMPORT_TEMPLATE_HEADERS)

        for idx, header in enumerate(normalized_headers):
            if not header:
                continue
            if header not in allowed_set:
                unknown_headers.append(header)
                continue
            if header in header_index:
                duplicate_headers.append(header)
                continue
            header_index[header] = idx

        if duplicate_headers:
            raise MaterialImportError(
                {"file": [f"Duplicate column headers found: {', '.join(sorted(set(duplicate_headers)))}."]}
            )
        if unknown_headers:
            raise MaterialImportError(
                {"file": [f"Unsupported columns: {', '.join(unknown_headers)}. Expected: {', '.join(IMPORT_TEMPLATE_HEADERS)}."]}
            )

        missing_headers = [col for col in REQUIRED_IMPORT_HEADERS if col not in header_index]
        if missing_headers:
            raise MaterialImportError(
                {"file": [f"Missing required columns: {', '.join(missing_headers)}."]}
            )

        parsed_rows = []
        for row_number, cells in enumerate(row_iter, start=2):
            row_cells = list(cells) if cells else []

            def _cell_at(col_name):
                col_idx = header_index.get(col_name)
                if col_idx is None or col_idx >= len(row_cells):
                    return None
                return row_cells[col_idx]

            raw_values = {col: _cell_at(col) for col in IMPORT_TEMPLATE_HEADERS}
            if all(_clean_text(v) == "" for v in raw_values.values()):
                continue

            if len(parsed_rows) >= MAX_IMPORT_ROWS:
                raise MaterialImportError(
                    {"file": [f"Workbook exceeds the maximum limit of {MAX_IMPORT_ROWS} data rows."]}
                )

            raw_rate_cell = raw_values["rate"]
            if raw_rate_cell is None:
                raw_rate_str = None
            elif isinstance(raw_rate_cell, bool):
                raw_rate_str = str(raw_rate_cell)
            elif isinstance(raw_rate_cell, float):
                raw_rate_str = repr(raw_rate_cell)
            else:
                raw_rate_str = str(raw_rate_cell).strip()

            parsed_rows.append({
                "rowNumber": row_number,
                "category": _clean_text(raw_values["category"]),
                "subcategory": _clean_text(raw_values["subcategory"]),
                "name": _clean_text(raw_values["name"]),
                "unit": _clean_text(raw_values["unit"]),
                "supplier": _clean_text(raw_values["supplier"]),
                "rawRate": raw_rate_str,
            })
    finally:
        workbook.close()

    if not parsed_rows:
        raise MaterialImportError({"file": ["Workbook contains no material data rows."]})

    return parsed_rows


def sign_preview_payload(*, user_id, rows):
    payload = {
        "nonce": uuid.uuid4().hex,
        "user_id": user_id,
        "rows": [
            {
                "rowNumber": row["rowNumber"],
                "category": row["category"],
                "subcategory": row["subcategory"],
                "name": row["name"],
                "unit": row["unit"],
                "supplier": row["supplier"],
                "rawRate": row["rawRate"],
            }
            for row in rows
        ],
    }
    compressed = zlib.compress(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    encoded = base64.urlsafe_b64encode(compressed).decode("ascii")
    signer = TimestampSigner(salt=_SIGNER_SALT)
    return signer.sign(encoded)


def unsign_preview_payload(*, preview_token, user_id):
    if not isinstance(preview_token, str) or not preview_token.strip():
        raise MaterialImportError({"previewToken": ["A valid preview token is required."]})

    signer = TimestampSigner(salt=_SIGNER_SALT)
    try:
        encoded = signer.unsign(preview_token.strip(), max_age=IMPORT_TOKEN_TTL_SECONDS)
    except SignatureExpired as exc:
        raise MaterialImportError({"previewToken": ["Import preview expired. Please upload and preview the file again."]}) from exc
    except BadSignature as exc:
        raise MaterialImportError({"previewToken": ["Invalid or tampered import preview token."]}) from exc

    try:
        compressed = base64.urlsafe_b64decode(encoded.encode("ascii"))
        payload = json.loads(zlib.decompress(compressed).decode("utf-8"))
    except Exception as exc:
        raise MaterialImportError({"previewToken": ["Malformed import preview token."]}) from exc

    if not isinstance(payload, dict) or payload.get("user_id") != user_id:
        raise MaterialImportError(
            {"previewToken": ["Import preview token does not belong to the current user."]},
            status_code=403,
        )

    nonce = payload.get("nonce")
    rows = payload.get("rows")
    if not nonce or not isinstance(rows, list) or not rows:
        raise MaterialImportError({"previewToken": ["Malformed import preview payload."]})

    if cache.get(_used_nonce_cache_key(nonce)):
        raise MaterialImportError({"previewToken": ["This import preview has already been confirmed."]})

    return nonce, rows


def _used_nonce_cache_key(nonce):
    return f"materials_import_used_nonce:{nonce}"


def _inflight_nonce_cache_key(nonce):
    return f"materials_import_inflight_nonce:{nonce}"


def acquire_nonce_lock(nonce):
    return cache.add(_inflight_nonce_cache_key(nonce), True, timeout=30)


def release_nonce_lock(nonce):
    cache.delete(_inflight_nonce_cache_key(nonce))


def mark_nonce_consumed(nonce):
    cache.set(_used_nonce_cache_key(nonce), True, timeout=IMPORT_TOKEN_TTL_SECONDS + 300)
