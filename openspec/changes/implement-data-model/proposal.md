# Proposal

## Why

TestimonialHub currently has only a minimal Django project scaffold with an empty `AbstractUser` subclass (`accounts.User` using auto-increment integer IDs and username-based login) and no domain tables. Implementing the approved 19-table MVP data model documented in `docs/data-model.md` establishes the core relational schema, multi-tenant workspace boundary, billing entitlements, consent/revision integrity, widget delivery contracts, and operational retention foundations needed before building application endpoints and UI workflows.

## What Changes

- **BREAKING** Replace the placeholder `accounts.User` (`AbstractUser` with `BigAutoField` and `username`) with a UUIDv7, email-only custom `User` model (`email`, `email_normalized`, `email_verified_at`, `timezone`, `locale`, `deleted_at`) and update existing `accounts` auth endpoints, serializers, admin registration, and initial migration.
- Introduce centralized UUIDv7 primary key generation (`new_uuid()` via `uuid6`) and shared soft-delete/timestamp base abstractions across all domain models.
- Implement the 8 Django apps and 19 domain tables defined in `docs/data-model.md`:
  - `accounts`: `user`
  - `workspaces`: `workspace`, `workspace_membership`
  - `billing`: `plan`, `plan_price`, `subscription`, `stripe_webhook_event`
  - `spaces`: `space`, `space_form_field`
  - `testimonials`: `testimonial`, `testimonial_answer`, `testimonial_revision`
  - `widgets`: `widget`, `widget_space`, `widget_testimonial`
  - `files`: `file_asset`
  - `operations`: `audit_log`, `email_outbox`, `space_daily_stat`
- Implement core data-layer invariants, services, and query contracts required by the data-model definition of done: atomic signup provisioning (user + personal workspace + `OWNER` membership + `FREE` subscription), space system-field seeding, plan seeding (`FREE` and `PRO`), concurrent plan-limit enforcement, reusable public widget eligibility queryset, soft-delete/purge and retention tasks, transactional email outbox enqueue/dispatch, idempotent `space_daily_stat` recomputation, and cross-tenant non-revealing 404 isolation.

## Capabilities

### New Capabilities
- `identity-auth`: Custom UUIDv7 email-only `User` model, normalized email uniqueness, verification/timezone/locale fields, soft-delete user lifecycle, and atomic signup provisioning of a personal workspace, `OWNER` membership, and `FREE` subscription.
- `workspace-tenancy`: Multi-tenant `Workspace` and `WorkspaceMembership` models (`OWNER`, `ADMIN`, `EDITOR`, `BILLING`, `VIEWER`), reserved slug validation, single-owner invariant, soft delete, and non-revealing cross-tenant isolation.
- `billing-subscriptions`: `Plan`, `PlanPrice`, `Subscription`, and `StripeWebhookEvent` models, `FREE`/`PRO` plan seeding, concurrency-safe plan limit enforcement (`SELECT ... FOR UPDATE` / SQLite `BEGIN IMMEDIATE`), and idempotent Stripe webhook event tracking.
- `spaces-and-forms`: `Space` and `SpaceFormField` models, space lifecycle (`DRAFT`, `ACTIVE`, `PAUSED`, `ARCHIVED`) with `public_slug` freezing on first activation, soft delete, and automatic seeding of the nine system form fields plus custom field options.
- `testimonials-and-revisions`: `Testimonial`, `TestimonialAnswer`, and append-only `TestimonialRevision` models, plain-text content rules, consent tracking with `consented_content_hash` and `consent_renewal_required`, material-edit unpublishing, moderation/curation flags, and 90-day abuse metadata.
- `widgets-and-delivery`: `Widget`, `WidgetSpace`, and `WidgetTestimonial` models, `SPACES`/`CURATED` source modes, rotatable `public_key`, versioned JSON `config`, and the single reusable public widget eligibility queryset.
- `file-assets`: Workspace-scoped `FileAsset` model with scan/readiness lifecycle (`PENDING_UPLOAD`, `QUARANTINED`, `READY`, `REJECTED`, `DELETED`), typed FKs from `Space` and `Testimonial`, and soft delete.
- `operations-and-retention`: Append-only PII-free `AuditLog`, transactional `EmailOutbox` with atomic worker claiming and retry backoff, idempotent `SpaceDailyStat` aggregation, and scheduled purge/scrub retention jobs (30/90/180-day and 12-month lifecycles).

### Modified Capabilities
<!-- No existing OpenSpec capabilities exist yet. -->

## Impact

- **Backend apps & settings (`TestimonialSite.Api/`)**: Adds `workspaces`, `billing`, `spaces`, `testimonials`, `widgets`, `files`, and `operations` to `INSTALLED_APPS`; introduces a shared `core` module (or base models/helpers) for `new_uuid()` and soft-delete managers; rewrites `accounts` models, serializers, views, admin, tests, and `0001_initial.py`.
- **Dependencies**: Adds `uuid6` to `TestimonialSite.Api/requirements.txt` (and `requirements.lock.txt`).
- **Database & migrations**: Requires resetting the local development SQLite database (`db.sqlite3`) and recreating `accounts/migrations/0001_initial.py` so `accounts.User` uses UUIDv7 before any dependent migrations run; all constraints and indexes must remain portable across SQLite, MySQL 8.0, and PostgreSQL.
- **Background tasks (`config/celery.py`)**: Adds Celery tasks / management commands for email outbox dispatch, daily stats recomputation, soft-delete purge, abuse-data scrub, webhook payload purge, email retention, audit retention, and orphan file cleanup.
