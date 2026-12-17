---
description: Cloudinary file storage and ReportLab PDF generation
globs:
  - "apps/designs/**/*.py"
  - "apps/documents/**/*.py"
  - "apps/quotations/**/*.py"
  - "integrations/**/*.py"
  - "apps/**/services.py"
alwaysApply: true
---

# File Storage

Cloudinary stores uploaded media bytes. SQLite stores metadata and references.

## Upload workflow

1. Authenticate Admin.
2. Validate business context.
3. Validate metadata.
4. Validate file type and size.
5. Upload to Cloudinary.
6. Save database metadata.
7. Audit operation where required.

Recommended metadata:

- cloudinary_public_id
- secure_url
- resource_type
- original_filename
- file_type
- file_size
- uploaded_by
- uploaded_at

Never expose Cloudinary credentials. Use environment variables.

## Design files

Project-scoped. Types: Floor Plan, 3D Render, Mood Board, CAD, Other.

## Documents

Client required. Project optional.

If project is set, `project.client_id` must equal `document.client_id`.

Types: Agreement, Contract, General, Other, Report

Statuses: Active, Archived

No organization-level documents.

## Quotation PDFs

ReportLab generates PDF for a specific QuotationVersion.

PDF URL stored on the version. Do not recalculate from current BOQ/Material data.

## Report PDFs

ReportLab generates report PDFs from selector data.

Upload generated PDF to Cloudinary. Save as Document type Report.

ReportLab does not store files.
