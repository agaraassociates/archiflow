# Architecture Rules

## Purpose

Define the Agara Architect backend architecture Cursor must follow.

Product name: **Agara Architect**. ArchiFlow is prototype UI branding only.

## Core Architecture

- Monolithic Django + Django REST Framework
- SQLite database
- 13 Django apps (see `docs/backend-architecture.md`)
- Do not introduce microservices without explicit requirement

## Request Flow

Request
→ DRF Authentication (Token)
→ Permission (Admin)
→ Serializer / Validation
→ Service or Selector
→ ORM
→ SQLite / Cloudinary
→ Response

## Layer Responsibilities

### Models

- Persistent data, relationships, constraints, indexes, timestamps, soft-delete state
- No complex multi-model workflows inside models

### Serializers

- API input validation, relationship validation, response representation

### Views / ViewSets

Thin layer: authenticate, authorize, validate, delegate to service/selector.

### Services

- Multi-model workflows, transactions, BOQ→quotation, versioning, file workflows, audit logging, Cloudinary/ReportLab orchestration

### Selectors

- Complex reads, dashboard, reports, upcoming events, finance summaries

## Core Domain

Client → Project

Project → Project Services, Design, BOQ, Quotations, Documents, Calendar Events, Finance, Milestones

No Tenant model.

## Access Model

- Only Admin has application/web access
- Clients are business records, not application users
- No client portal in Current Implementation

## Authentication

Email + password login. DRF TokenAuthentication. No signup. No JWT/OAuth.

## Architecture Change Rule

Before changing architecture: inspect repository, models, migrations, serializers, views, services, selectors, permissions, tests. Preserve documented behavior unless requirements explicitly change.
