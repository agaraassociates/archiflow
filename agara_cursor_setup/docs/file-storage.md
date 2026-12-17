# File Storage

Agara Architect file handling.

## Cloudinary

Stores uploaded media bytes. SQLite stores metadata and references.

Metadata: public ID, secure URL, resource type, filename, file type, size, uploader, timestamp.

Validate file type and size before upload. Never hard-code Cloudinary credentials.

## Design Files

Project-scoped uploads to Cloudinary.

Types: Floor Plan, 3D Render, Mood Board, CAD, Other

## Documents

Client required. Project optional.

If project is set, project.client must equal document.client.

Types: Agreement, Contract, General, Other, Report

Statuses: Active, Archived

**No organization-level documents.**

## Quotation PDFs

ReportLab generates PDF for a specific QuotationVersion.

Upload to Cloudinary. Store URL on the version record.

Do not regenerate historical values from current BOQ data.

## Report PDFs

ReportLab generates report PDFs from selector data.

Upload to Cloudinary. Save as Document with type Report.

ReportLab does not persist files.

## Integration Location

Vendor code in `integrations/cloudinary/` and `integrations/reportlab/`.

Orchestration from services.
