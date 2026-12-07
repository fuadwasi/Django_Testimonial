# Data Model — TestimonialHub MVP

**Status:** Approved design, pre-implementation
**Date:** 2026-12-07
**Source:** `docs/Tailored_Testimonial_SaaS_PRD_SRS_With_Django.md` (v1.0, proposed MVP)
**Scope:** 19 domain tables for the MVP, with seams for Phase 2 (teams, curated walls, view analytics)
**Method:** Decision-by-decision interview; each decision is recorded in §2. No models, migrations, or application code exist from this document.

---

## 1. Scope and model at a glance

The workspace is the tenant and billing boundary. A user owns a workspace through a membership row, a workspace owns spaces, a space receives testimonials, and a workspace publishes widgets that select testimonials either from spaces or by explicit curation.

```text
User ──< WorkspaceMembership >── Workspace ──1 Subscription ──1 Plan
                                    │              └──< PlanPrice
                                    ├──< Space ──< SpaceFormField
                                    │      └──< Testimonial ──< TestimonialAnswer
                                    │              ├──< TestimonialRevision
                                    │              └── avatar_file ──> FileAsset
                                    ├──< Widget ──< WidgetSpace >── Space
                                    │      └──< WidgetTestimonial >── Testimonial
                                    ├──< FileAsset
                                    ├──< AuditLog
                                    ├──< EmailOutbox
                                    └──< SpaceDailyStat (via Space)

StripeWebhookEvent stands alone as an idempotency/delivery log.
```

**19 domain tables**

| # | Table | Group |
|---|---|---|
| 1 | `user` | Identity |
| 2 | `workspace` | Tenancy |
| 3 | `workspace_membership` | Tenancy |
| 4 | `plan` | Billing |
| 5 | `plan_price` | Billing |
| 6 | `subscription` | Billing |
| 7 | `stripe_webhook_event` | Billing |
| 8 | `space` | Collection |
| 9 | `space_form_field` | Collection |
| 10 | `testimonial` | Collection |
| 11 | `testimonial_answer` | Collection |
| 12 | `testimonial_revision` | Collection |
| 13 | `widget` | Delivery |
| 14 | `widget_space` | Delivery |
| 15 | `widget_testimonial` | Delivery |
| 16 | `file_asset` | Assets |
| 17 | `audit_log` | Operations |
| 18 | `email_outbox` | Operations |
| 19 | `space_daily_stat` | Operations |

Django's built-in `auth_*`, `django_session`, `django_admin_log`, and `django_migrations` tables remain untouched and are not restated here.

---

## 2. Decision record

| # | Decision | Chosen rule |
|---|---|---|
| 1 | Identity | Custom user, UUIDv7 PK, email-only login, unique normalized email, `email_verified_at`, no username |
| 2 | Ownership | Membership-only; one `OWNER` membership per workspace; one personal workspace created at signup |
| 3 | Space lifecycle | `DRAFT`, `ACTIVE`, `PAUSED`, `ARCHIVED`, plus 30-day soft delete; paused keeps widgets, archived hides them |
| 4 | Public slug | `<name>-<5 random chars>`, lowercase, global unique; editable only in `DRAFT`; frozen at first activation |
| 5 | Forms | Normalized `space_form_field` + typed standard columns on `testimonial` + `testimonial_answer` for custom fields |
| 6 | Moderation | `PENDING`, `PUBLISHED`, `HIDDEN`; consent booleans + timestamps + policy version; favorite/Wall-of-Love independent |
| 7 | Contributor data | Name/email snapshot, indexed normalized email (not unique); HMAC IP hash + truncated UA with 90-day retention |
| 8 | Edits | Append-only revisions, `consented_content_hash`, `consent_renewal_required`; material edits unpublish |
| 9 | Widgets | `SPACES` or `CURATED` source mode; two join tables; versioned JSON appearance; rotatable public key |
| 10 | Billing | `plan` (limits) + `plan_price` (money) + one `subscription` per workspace; free is a plan with status `ACTIVE` |
| 11 | Stripe events | Unique provider event ID, status/attempts, raw payload retained 180 days |
| 12 | Files | Workspace-scoped `file_asset` with scan status; typed FKs from testimonial/space |
| 13 | Audit | One append-only log; namespaced actions; identifiers and transitions only, no PII |
| 14 | Deletion | 30-day grace, immediate quota release, ordered purge, account deletion must resolve owned workspace |
| 15 | Email | Single transactional outbox; 60-second configurable dispatcher; retries/backoff; dedupe key |
| 16 | Analytics | `space_daily_stat` per space per UTC day; idempotent recompute of today+yesterday every 10 minutes |
| 17 | Space presentation | Copy in columns, `logo_file_id`, versioned `theme_config` JSON, rating scale in the rating field's `options` |
| 18 | Conventions | UUIDv7 PKs, UTC timestamps, singular snake_case tables, user timezone/locale, integer minor-unit money |
| 19 | Referential actions | `PROTECT` across aggregate boundaries, `CASCADE` for owned detail, `SET NULL` for audit/outbox/file refs |

---

## 3. Conventions

### 3.1 Identifiers

- Every domain table uses a UUIDv7 primary key stored in a `UUIDField`.
  - On PostgreSQL this is a native `uuid` (16 bytes).
  - On MySQL and SQLite Django stores it as `char(32)` without hyphens.
  - The engine representation is deliberately not exposed; APIs serialize the canonical hyphenated form.
- UUIDv7 is time-ordered for index locality on InnoDB, but remains non-sequential and unguessable for users.
- Pure join tables (`widget_space`, `widget_testimonial`, `space_daily_stat`) use composite primary keys; this is the only exception to the UUID PK rule.
- UUIDv7 generation requires a small dependency (`uuid6`) on Python 3.12; a single `new_uuid()` helper is the only call site.

### 3.2 Time

- All timestamps are timezone-aware UTC (`timestamptz` / Django `DateTimeField` with `USE_TZ=True`).
- Calendar buckets use `DateField` only in `space_daily_stat`; `stat_date` is a UTC date.
- `created_at` and `updated_at` exist on mutable tables. Append-only tables (`audit_log`, `testimonial_revision`, `stripe_webhook_event` before processing) use a single event timestamp instead of `updated_at`.
- `user.timezone` is an IANA name (default `UTC`); `user.locale` defaults to `en`. Presentation converts timestamps; storage never does.

### 3.3 Naming and text

- Tables are singular `snake_case`; columns are `snake_case`.
- Emails are stored twice: `email` as entered/trimmed for display, `email_normalized` lowercased for uniqueness/lookup. The application enforces `email_normalized = lower(trim(email))`.
- Slugs are stored lowercase `[a-z0-9-]`; display names preserve the user's casing.
- Money is an integer `amount_minor` plus ISO-4217 `currency` (for example `999` + `USD`). No floats.

### 3.4 JSON whitelist

JSON is allowed only where the shape is presentation or extension data and is validated at the application boundary:

| Table | Column | Schema version |
|---|---|---|
| `space` | `theme_config` | `theme_schema_version` |
| `space_form_field` | `options` | implicit per `field_type` |
| `testimonial_revision` | `snapshot` | implicit, revision-scoped |
| `widget` | `config` | `config_schema_version` |
| `audit_log` | `metadata` | none |
| `email_outbox` | `context` | none |
| `stripe_webhook_event` | `payload` | Stripe `api_version` |

Any other JSON column requires a documented reason and a validation schema.

### 3.5 Soft delete

- Entities with `deleted_at`: `user`, `workspace`, `space`, `testimonial`, `widget`, `file_asset`.
- Default manager (`objects`) excludes `deleted_at IS NOT NULL`; `all_objects` is reserved for purge, admin, and restore paths.
- API detail lookups never use `all_objects`, so a deleted row behaves as `404`.
- Unique constraints apply to soft-deleted rows too. A soft-deleted workspace keeps its slug, and a soft-deleted user keeps the email until purge; both are freed only by the purge job.

---

## 4. ER diagram

```mermaid
erDiagram
    USER ||--o{ WORKSPACE_MEMBERSHIP : joins
    WORKSPACE ||--o{ WORKSPACE_MEMBERSHIP : has
    WORKSPACE ||--|| SUBSCRIPTION : billed_by
    PLAN ||--o{ SUBSCRIPTION : defines
    PLAN ||--o{ PLAN_PRICE : priced_as
    PLAN_PRICE ||--o{ SUBSCRIPTION : purchased_at

    WORKSPACE ||--o{ SPACE : owns
    SPACE ||--o{ SPACE_FORM_FIELD : configures
    SPACE ||--o{ TESTIMONIAL : receives
    SPACE ||--o{ SPACE_DAILY_STAT : aggregates

    TESTIMONIAL ||--o{ TESTIMONIAL_ANSWER : has
    SPACE_FORM_FIELD ||--o{ TESTIMONIAL_ANSWER : answered_by
    TESTIMONIAL ||--o{ TESTIMONIAL_REVISION : versions
    FILE_ASSET ||--o{ TESTIMONIAL : avatar
    FILE_ASSET ||--o{ SPACE : logo

    WORKSPACE ||--o{ WIDGET : publishes
    WIDGET ||--o{ WIDGET_SPACE : includes
    SPACE ||--o{ WIDGET_SPACE : included_in
    WIDGET ||--o{ WIDGET_TESTIMONIAL : curates
    TESTIMONIAL ||--o{ WIDGET_TESTIMONIAL : curated_in

    WORKSPACE ||--o{ FILE_ASSET : stores
    WORKSPACE ||--o{ AUDIT_LOG : records
    WORKSPACE ||--o{ EMAIL_OUTBOX : queues
    USER ||--o{ EMAIL_OUTBOX : receives
```

`STRIPE_WEBHOOK_EVENT` is intentionally not related by FK: it is an infrastructure log keyed by Stripe's event ID and must survive tenant changes.

---

## 5. Table specifications

Type notation: `uuid` = UUIDv7, `timestamptz` = UTC timestamp, `json` = engine JSON type (jsonb on PostgreSQL, JSON on MySQL 8.0, JSON1-backed text on SQLite), `varchar(n)` = maximum length enforced by the model.

### 5.1 `user`

Custom Django user. Created before the first migration (`AUTH_USER_MODEL`).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `email` | varchar(254) | no | — | Display form, trimmed |
| `email_normalized` | varchar(254) | no | — | Lowercase; unique |
| `password` | varchar(128) | no | — | Django hash; never plaintext |
| `email_verified_at` | timestamptz | yes | null | Null until verified |
| `is_active` | boolean | no | true | Sign-in gate |
| `is_staff` | boolean | no | false | Django admin access |
| `is_superuser` | boolean | no | false | Django permission flag |
| `timezone` | varchar(64) | no | `UTC` | IANA zone for rendering |
| `locale` | varchar(16) | no | `en` | BCP-47 display preference |
| `last_login` | timestamptz | yes | null | Django-managed |
| `deleted_at` | timestamptz | yes | null | Soft delete |
| `created_at` | timestamptz | no | now() | |
| `updated_at` | timestamptz | no | now() | |

**Constraints and indexes**
- Unique `(email_normalized)`.
- Index `(deleted_at)`.
- Application invariant: passwords only through Django hashers; email changes reset `email_verified_at` to null.
- Django adds `groups` and `user_permissions` M2M tables from `PermissionsMixin`.

### 5.2 `workspace`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `name` | varchar(120) | no | — | Display name |
| `slug` | varchar(80) | no | — | Lowercase, URL-safe, globally unique |
| `is_active` | boolean | no | true | Operational switch |
| `deleted_at` | timestamptz | yes | null | Soft delete |
| `created_at` | timestamptz | no | now() | |
| `updated_at` | timestamptz | no | now() | |

**Constraints and indexes**
- Unique `(slug)`; reserved names blocked at the service layer (`api`, `admin`, `app`, `s`, `widgets`, `static`, `media`, `public`, `health`).
- Index `(deleted_at)`.

### 5.3 `workspace_membership`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `workspace_id` | uuid | no | — | FK → `workspace` `ON DELETE CASCADE` |
| `user_id` | uuid | no | — | FK → `user` `ON DELETE CASCADE` |
| `role` | varchar(16) | no | `OWNER` | `OWNER`, `ADMIN`, `EDITOR`, `BILLING`, `VIEWER` |
| `created_at` | timestamptz | no | now() | Join time |
| `updated_at` | timestamptz | no | now() | |

**Constraints and indexes**
- Unique `(workspace_id, user_id)`.
- Check `role IN (...)`.
- Index `(user_id)`, `(workspace_id, role)`.
- Invariant: exactly one `OWNER` per workspace, enforced by the workspace-creation service and a test. A portable partial unique index is not available on MySQL 8.0 and SQLite, so this is not a database constraint.
- Phase 2 invitations insert additional membership rows; no schema change.

### 5.4 `plan`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `code` | varchar(16) | no | — | `FREE`, `PRO` |
| `name` | varchar(64) | no | — | Display name |
| `max_spaces` | integer | no | — | > 0 |
| `max_testimonials_per_space` | integer | no | — | > 0 |
| `is_active` | boolean | no | true | Retire without deleting |
| `created_at` | timestamptz | no | now() | |
| `updated_at` | timestamptz | no | now() | |

**Constraints and indexes**
- Unique `(code)`.
- Checks `max_spaces > 0`, `max_testimonials_per_space > 0`.
- Limits are read from this table for every entitlement decision; they are never copied onto workspaces or subscriptions.

### 5.5 `plan_price`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `plan_id` | uuid | no | — | FK → `plan` `ON DELETE CASCADE` |
| `currency` | char(3) | no | — | ISO-4217, uppercase |
| `interval` | varchar(8) | no | — | `MONTH`, `YEAR` |
| `amount_minor` | integer | no | — | >= 0 |
| `stripe_price_id` | varchar(255) | yes | null | Unique where present |
| `is_active` | boolean | no | true | Sellable switch |
| `created_at` | timestamptz | no | now() | |
| `updated_at` | timestamptz | no | now() | |

**Constraints and indexes**
- Unique `(plan_id, currency, interval)`.
- Unique `(stripe_price_id)` (multiple NULLs allowed on all three engines).
- Check `amount_minor >= 0`, `interval IN ('MONTH','YEAR')`, `currency = upper(currency)` at the application boundary.

### 5.6 `subscription`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `workspace_id` | uuid | no | — | FK → `workspace` `ON DELETE PROTECT`; unique |
| `plan_id` | uuid | no | — | FK → `plan` `ON DELETE PROTECT` |
| `plan_price_id` | uuid | yes | null | FK → `plan_price` `ON DELETE PROTECT`; null for free |
| `provider` | varchar(16) | yes | null | `STRIPE` or null |
| `provider_customer_id` | varchar(255) | yes | null | Stripe `cus_…` |
| `provider_subscription_id` | varchar(255) | yes | null | Stripe `sub_…`; unique |
| `status` | varchar(16) | no | `ACTIVE` | `PENDING`, `TRIALING`, `ACTIVE`, `PAST_DUE`, `CANCELED`, `INCOMPLETE` |
| `current_period_start` | timestamptz | yes | null | Provider-reported |
| `current_period_end` | timestamptz | yes | null | Provider-reported |
| `cancel_at_period_end` | boolean | no | false | Scheduled cancellation |
| `canceled_at` | timestamptz | yes | null | When cancellation was requested |
| `created_at` | timestamptz | no | now() | |
| `updated_at` | timestamptz | no | now() | |

**Constraints and indexes**
- Unique `(workspace_id)`; unique `(provider_subscription_id)`.
- Index `(provider_customer_id)`, `(status, current_period_end)`.
- Free workspaces: `plan = FREE`, `status = ACTIVE`, `provider`/price/subscription IDs null.
- Every workspace gets a row at creation, so entitlements never depend on "no row means free".

### 5.7 `stripe_webhook_event`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `provider_event_id` | varchar(255) | no | — | Stripe `evt_…`; unique |
| `event_type` | varchar(120) | no | — | e.g. `invoice.paid` |
| `api_version` | varchar(32) | yes | null | Stripe API version |
| `status` | varchar(16) | no | `RECEIVED` | `RECEIVED`, `PROCESSING`, `PROCESSED`, `FAILED`, `IGNORED` |
| `attempts` | smallint | no | 0 | Processing attempts |
| `last_error` | text | yes | null | Failure summary |
| `payload` | json | no | — | Raw event, retained 180 days |
| `received_at` | timestamptz | no | now() | |
| `processed_at` | timestamptz | yes | null | Set on success/ignore |

**Constraints and indexes**
- Unique `(provider_event_id)` — duplicate events are detected at insert.
- Check `status IN (...)`.
- Index `(status, received_at)`, `(event_type)`.
- No workspace FK: the log must survive tenant deletion; the payload/event references Stripe customer IDs.
- Handler policy: verify signature → insert/ignore duplicate → upsert the subscription from the latest provider state → mark `PROCESSED`. Out-of-order events converge because each event triggers a state fetch, not a diff application.

### 5.8 `space`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `workspace_id` | uuid | no | — | FK → `workspace` `ON DELETE PROTECT` |
| `name` | varchar(120) | no | — | Internal name |
| `title` | varchar(160) | no | — | Public heading |
| `subtitle` | varchar(240) | yes | null | Public subheading |
| `description` | text | yes | null | Optional introduction |
| `confirmation_message` | text | yes | null | Success-state copy; default applied by API |
| `public_slug` | varchar(80) | no | — | Lowercase; unique globally |
| `slug_frozen_at` | timestamptz | yes | null | Set on first activation |
| `status` | varchar(16) | no | `DRAFT` | `DRAFT`, `ACTIVE`, `PAUSED`, `ARCHIVED` |
| `logo_file_id` | uuid | yes | null | FK → `file_asset` `ON DELETE SET NULL` |
| `theme_config` | json | no | `{}` | Presentation only |
| `theme_schema_version` | smallint | no | 1 | Validation version |
| `deleted_at` | timestamptz | yes | null | Soft delete |
| `created_at` | timestamptz | no | now() | |
| `updated_at` | timestamptz | no | now() | |

**Constraints and indexes**
- Unique `(public_slug)` — a slug is never reused, even after soft delete/purge.
- Check `status IN (...)`.
- Check `status NOT IN ('ACTIVE','PAUSED') OR slug_frozen_at IS NOT NULL` — active/paused spaces always have a frozen URL. Archiving a never-activated draft leaves `slug_frozen_at` null, which is harmless because archived pages are 404.
- Index `(workspace_id, status, deleted_at)`, `(workspace_id, created_at)`.
- Slug format `^[a-z0-9](?:[a-z0-9-]{1,78}[a-z0-9])$`, no leading/trailing hyphen, reserved names rejected at the service layer.

Lifecycle semantics:

| Status | Public page | Submissions | Widget-eligible |
|---|---|---|---|
| `DRAFT` | 404 | No | No |
| `ACTIVE` | Rendered | Yes | Yes |
| `PAUSED` | "Not accepting responses" | No | Yes |
| `ARCHIVED` | 404 | No | No |

### 5.9 `space_form_field`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `space_id` | uuid | no | — | FK → `space` `ON DELETE CASCADE` |
| `field_key` | varchar(40) | no | — | Stable key; never reused within a space |
| `system_key` | varchar(40) | yes | null | Built-in field identifier; null for custom |
| `label` | varchar(120) | no | — | Rendered label |
| `field_type` | varchar(16) | no | — | `TEXT`, `LONG_TEXT`, `EMAIL`, `URL`, `PHOTO`, `RATING`, `CHOICE` |
| `placeholder` | varchar(160) | yes | null | |
| `help_text` | varchar(240) | yes | null | |
| `is_required` | boolean | no | false | |
| `is_enabled` | boolean | no | true | Disabled fields keep historical answers |
| `sort_order` | smallint | no | 0 | Rendering order |
| `options` | json | yes | null | `CHOICE`: choices; `RATING`: min/max |
| `created_at` | timestamptz | no | now() | |
| `updated_at` | timestamptz | no | now() | |

**Constraints and indexes**
- Unique `(space_id, field_key)`.
- Unique `(space_id, system_key)`; multiple NULLs are allowed, so custom fields do not collide.
- Check `field_type IN (...)`.
- Index `(space_id, sort_order)`.
- System fields are seeded per space:

| `system_key` | Type | Required | Enabled by default |
|---|---|---|---|
| `full_name` | TEXT | yes | yes (cannot be disabled) |
| `email` | EMAIL | yes | yes (cannot be disabled) |
| `content` | LONG_TEXT | yes | yes (cannot be disabled) |
| `company` | TEXT | no | no |
| `job_title` | TEXT | no | no |
| `website` | URL | no | no |
| `social_url` | URL | no | no |
| `photo` | PHOTO | no | no |
| `rating` | RATING | no | no (scale defaults `{"min":1,"max":5}`) |

- Custom choices example: `{"choices":[{"key":"founder","label":"Founder"},{"key":"marketer","label":"Marketer"}]}`.
- Disabling a field does not delete answers; deletion is only allowed when no `testimonial_answer` references it (enforced by `PROTECT`).

### 5.10 `testimonial`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `space_id` | uuid | no | — | FK → `space` `ON DELETE PROTECT` |
| `contributor_name` | varchar(120) | no | — | Snapshot, as typed |
| `contributor_email` | varchar(254) | no | — | Private, as typed |
| `contributor_email_normalized` | varchar(254) | no | — | Lowercase; indexed, not unique |
| `company_name` | varchar(120) | yes | null | |
| `job_title` | varchar(120) | yes | null | |
| `website_url` | varchar(500) | yes | null | |
| `social_url` | varchar(500) | yes | null | Single URL in MVP |
| `avatar_file_id` | uuid | yes | null | FK → `file_asset` `ON DELETE SET NULL` |
| `content` | text | no | — | Plain text only, never HTML |
| `rating` | smallint | yes | null | Validated against the rating field's options |
| `public_display_consent` | boolean | no | false | |
| `public_display_consent_at` | timestamptz | yes | null | |
| `social_sharing_consent` | boolean | no | false | |
| `social_sharing_consent_at` | timestamptz | yes | null | |
| `consent_policy_version` | varchar(32) | no | — | Consent wording version |
| `consented_content_hash` | varchar(64) | yes | null | SHA-256 of content + attribution at consent |
| `consent_renewal_required` | boolean | no | false | Set by material edits |
| `status` | varchar(16) | no | `PENDING` | `PENDING`, `PUBLISHED`, `HIDDEN` |
| `is_favorite` | boolean | no | false | Independent curation flag |
| `is_wall_of_love` | boolean | no | false | Independent curation flag |
| `submitted_ip_hash` | varchar(64) | yes | null | HMAC-SHA256, never raw IP |
| `submitted_user_agent` | varchar(255) | yes | null | Truncated |
| `abuse_data_expires_at` | timestamptz | yes | set at insert = `submitted_at + 90 days` | Drives the scrub job |
| `published_at` | timestamptz | yes | null | Last transition to published |
| `submitted_at` | timestamptz | no | now() | Business submission time |
| `deleted_at` | timestamptz | yes | null | Soft delete |
| `created_at` | timestamptz | no | now() | |
| `updated_at` | timestamptz | no | now() | |

**Constraints**

- Check `status IN ('PENDING','PUBLISHED','HIDDEN')`.
- Check `status <> 'PUBLISHED' OR public_display_consent = true` — publishing without consent is impossible.
- Check `public_display_consent = false OR public_display_consent_at IS NOT NULL`.
- Check `social_sharing_consent = false OR social_sharing_consent_at IS NOT NULL`.
- Check `public_display_consent = false OR consented_content_hash IS NOT NULL`.
- Rating range is not a fixed database check: the scale is per-space. The service validates `rating` against the enabled `rating` field's `options`; default scale is 1–5.
- Content is stored as plain text; HTML/script is rejected or escaped at the boundary, never rendered raw.

**Indexes**

| Index | Purpose |
|---|---|
| `(space_id, submitted_at DESC)` | Inbox default sort |
| `(space_id, status, submitted_at DESC)` | Status filters |
| `(space_id, is_favorite, submitted_at DESC)` | Favorites filter |
| `(space_id, is_wall_of_love, submitted_at DESC)` | Wall-of-Love filter |
| `(space_id, contributor_email_normalized)` | Search and unique-contributor counts |
| `(space_id, status, public_display_consent, consent_renewal_required)` | Widget eligibility |
| `(deleted_at)` | Soft-delete filtering |

### 5.11 `testimonial_answer`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `testimonial_id` | uuid | no | — | FK → `testimonial` `ON DELETE CASCADE` |
| `field_id` | uuid | no | — | FK → `space_form_field` `ON DELETE PROTECT` |
| `value_text` | text | no | — | Text, URL, or choice key |
| `created_at` | timestamptz | no | now() | |
| `updated_at` | timestamptz | no | now() | |

**Constraints and indexes**
- Unique `(testimonial_id, field_id)` — one answer per custom field.
- Index `(field_id)`.
- Only custom fields (`system_key IS NULL`) are stored here; built-in answers live in typed `testimonial` columns.
- For `CHOICE`, `value_text` stores the option `key`, validated against the field's `options`.

### 5.12 `testimonial_revision`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `testimonial_id` | uuid | no | — | FK → `testimonial` `ON DELETE CASCADE` |
| `revision_number` | integer | no | — | Starts at 1; strictly increasing |
| `snapshot` | json | no | — | Content + attribution at this revision |
| `change_type` | varchar(16) | no | — | `SUBMISSION`, `CONTENT`, `ATTRIBUTION`, `MODERATION`, `CONSENT` |
| `is_material` | boolean | no | false | Material changes force re-consent |
| `edited_by_user_id` | uuid | yes | null | Stored without FK so it survives user purge |
| `note` | varchar(240) | yes | null | Human reason |
| `created_at` | timestamptz | no | now() | Revision time |

**Constraints and indexes**
- Unique `(testimonial_id, revision_number)`.
- Check `change_type IN (...)`.
- Index `(testimonial_id, revision_number DESC)`, `(edited_by_user_id)`.
- Append-only: no update/delete by application code; rows are removed only when the testimonial is purged.
- Snapshot shape (validated at the boundary, no HTML):

```json
{
  "content": "We cut onboarding time by 40%.",
  "contributor_name": "Nadia Karim",
  "company_name": "Northwind",
  "job_title": "COO",
  "rating": 5
}
```

- A material `CONTENT` or `ATTRIBUTION` revision sets `is_material = true`, sets `testimonial.consent_renewal_required = true`, and moves the testimonial to `PENDING`. A `MODERATION` revision records publish/hide/unpublish transitions. A `CONSENT` revision records re-approval with a new timestamp/hash.

### 5.13 `widget`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `workspace_id` | uuid | no | — | FK → `workspace` `ON DELETE PROTECT` |
| `name` | varchar(120) | no | — | Internal name |
| `public_key` | varchar(40) | no | — | e.g. `wk_` + 22 base32 chars; unique |
| `source_mode` | varchar(8) | no | `SPACES` | `SPACES`, `CURATED` |
| `config` | json | no | `{}` | Layout/appearance; presentation only |
| `config_schema_version` | smallint | no | 1 | Validation version |
| `is_active` | boolean | no | true | Delivery switch |
| `last_rotated_at` | timestamptz | yes | null | Last key rotation |
| `deleted_at` | timestamptz | yes | null | Soft delete |
| `created_at` | timestamptz | no | now() | |
| `updated_at` | timestamptz | no | now() | |

**Constraints and indexes**
- Unique `(public_key)`.
- Check `source_mode IN ('SPACES','CURATED')`.
- Index `(workspace_id, deleted_at)`, `(workspace_id, is_active)`.
- Key rotation replaces `public_key`; the old key stops resolving immediately. Rotation is audited. A key-history table is deferred to Phase 2.
- `config` example:

```json
{
  "layout": "grid",
  "columns": 3,
  "theme": "dark",
  "maxItems": 6,
  "sort": "newest",
  "showRating": true,
  "showAvatar": false,
  "accentColor": "#2563eb",
  "cornerRadius": 12
}
```

### 5.14 `widget_space`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `widget_id` | uuid | no | — | FK → `widget` `ON DELETE CASCADE` |
| `space_id` | uuid | no | — | FK → `space` `ON DELETE CASCADE` |

**Constraints and indexes**
- PK `(widget_id, space_id)`.
- Index `(space_id)`.
- Used when `source_mode = 'SPACES'`. Ignored rows for other modes are rejected at the service layer.

### 5.15 `widget_testimonial`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `widget_id` | uuid | no | — | FK → `widget` `ON DELETE CASCADE` |
| `testimonial_id` | uuid | no | — | FK → `testimonial` `ON DELETE CASCADE` |
| `position` | smallint | no | 0 | Display order |

**Constraints and indexes**
- PK `(widget_id, testimonial_id)`.
- Index `(widget_id, position)`, `(testimonial_id)`.
- Position ties are allowed; the API orders by `position, testimonial_id` and the builder reindexes on save. No unique `(widget_id, position)` avoids MySQL's lack of deferrable constraints during reordering.
- Curated membership never overrides eligibility: the testimonial must still be published, consented, current, and in a non-archived space.

### 5.16 `file_asset`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `workspace_id` | uuid | no | — | FK → `workspace` `ON DELETE PROTECT` |
| `purpose` | varchar(24) | no | — | `TESTIMONIAL_AVATAR`, `SPACE_LOGO`, `WORKSPACE_LOGO` |
| `storage_key` | varchar(500) | no | — | Object-storage path; unique |
| `content_type` | varchar(100) | no | — | Validated image MIME |
| `size_bytes` | bigint | no | — | > 0; upload limit enforced |
| `checksum_sha256` | char(64) | no | — | Integrity/dedup |
| `width` | integer | yes | null | Decoded image width |
| `height` | integer | yes | null | Decoded image height |
| `status` | varchar(16) | no | `PENDING_UPLOAD` | `PENDING_UPLOAD`, `QUARANTINED`, `READY`, `REJECTED`, `DELETED` |
| `created_by_user_id` | uuid | yes | null | Stored without FK so it survives user purge |
| `deleted_at` | timestamptz | yes | null | Soft delete |
| `created_at` | timestamptz | no | now() | |
| `updated_at` | timestamptz | no | now() | |

**Constraints and indexes**
- Unique `(storage_key)`.
- Check `purpose IN (...)`, `status IN (...)`, `size_bytes > 0`.
- Index `(workspace_id, purpose)`, `(status, created_at)`.
- Consumers: `testimonial.avatar_file_id`, `space.logo_file_id`. Typed FKs are used instead of a polymorphic owner so referential integrity is enforceable.
- Only `status = 'READY'` files are served publicly; `QUARANTINED`/`REJECTED` fall back to initials/no logo.

### 5.17 `audit_log`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `workspace_id` | uuid | yes | null | FK → `workspace` `ON DELETE SET NULL` |
| `actor_user_id` | uuid | yes | null | Stored without FK so identity survives purge |
| `actor_type` | varchar(8) | no | `USER` | `USER`, `SYSTEM`, `STRIPE` |
| `action` | varchar(80) | no | — | Namespaced code, e.g. `testimonial.published` |
| `entity_type` | varchar(40) | yes | null | e.g. `testimonial`, `subscription` |
| `entity_id` | uuid | yes | null | Stored without FK; log outlives entities |
| `metadata` | json | yes | null | Transitions/identifiers only; no PII |
| `occurred_at` | timestamptz | no | now() | Event time |

**Constraints and indexes**
- Check `actor_type IN ('USER','SYSTEM','STRIPE')`.
- Index `(workspace_id, occurred_at DESC)`, `(entity_type, entity_id, occurred_at DESC)`, `(actor_user_id, occurred_at DESC)`.
- Append-only. No `updated_at`.
- Forbidden metadata: testimonial content, contributor name/email, card data, tokens, secrets.
- Action examples: `workspace.created`, `membership.invited`, `space.slug_frozen`, `space.archived`, `testimonial.published`, `testimonial.purged`, `widget.key_rotated`, `subscription.updated`, `workspace.purged`.

### 5.18 `email_outbox`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | UUIDv7 | PK |
| `workspace_id` | uuid | yes | null | FK → `workspace` `ON DELETE SET NULL` |
| `user_id` | uuid | yes | null | FK → `user` `ON DELETE SET NULL` |
| `template_code` | varchar(64) | no | — | Validated template name |
| `to_email` | varchar(254) | no | — | Recipient |
| `context` | json | no | `{}` | Render variables; no testimonial body |
| `status` | varchar(12) | no | `PENDING` | `PENDING`, `PROCESSING`, `SENT`, `FAILED`, `CANCELED` |
| `scheduled_at` | timestamptz | no | now() | Earliest send time |
| `attempts` | smallint | no | 0 | |
| `max_attempts` | smallint | no | 5 | |
| `locked_at` | timestamptz | yes | null | Worker claim time |
| `locked_by` | varchar(120) | yes | null | Worker identity |
| `provider_message_id` | varchar(255) | yes | null | Provider receipt |
| `last_error` | text | yes | null | |
| `dedupe_key` | varchar(160) | yes | null | Unique where present |
| `sent_at` | timestamptz | yes | null | |
| `created_at` | timestamptz | no | now() | |
| `updated_at` | timestamptz | no | now() | |

**Constraints and indexes**
- Unique `(dedupe_key)`; multiple NULLs allowed.
- Check `status IN (...)`.
- Index `(status, scheduled_at)`, `(workspace_id, created_at)`, `(provider_message_id)`.
- Transactional enqueue: the row is inserted in the same transaction as the business change.
- `scheduled_at` is set per message at enqueue time (immediate by default, or delayed), so the polling cadence and per-email timing are independent.
- Dispatcher every 60 seconds by default (`EMAIL_DISPATCH_INTERVAL_SECONDS`); it claims due rows atomically, sends, and updates status. Changing the interval requires configuration only, not a data migration.
- Retry backoff: 1m, 5m, 15m, 1h, 6h; after `max_attempts` the row is `FAILED` and stays visible for support.
- Stale `PROCESSING` rows are reclaimed after a lock timeout (default 10 minutes).

### 5.19 `space_daily_stat`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `space_id` | uuid | no | — | FK → `space` `ON DELETE CASCADE` |
| `stat_date` | date | no | — | UTC calendar day |
| `submissions` | integer | no | 0 | Non-deleted testimonials submitted that day |
| `rating_sum` | integer | no | 0 | Sum of non-null ratings |
| `rating_count` | integer | no | 0 | Count of non-null ratings |
| `distinct_contributors` | integer | no | 0 | Distinct `contributor_email_normalized` |
| `computed_at` | timestamptz | no | now() | Last recompute |

**Constraints and indexes**
- PK `(space_id, stat_date)`.
- Index `(stat_date)`.
- Only submission-time facts are stored. Published/pending/hidden counts remain live queries because moderation changes retroactively.
- Recomputed idempotently (upsert) for today + yesterday every 10 minutes (`ANALYTICS_REFRESH_MINUTES`), plus a nightly pass; a backfill command rebuilds arbitrary ranges.
- Workspace totals are the `SUM` across spaces; no workspace-level table is needed at MVP scale (max 25 spaces).
- No PII: counts and sums only.

---

## 6. Query contracts

### 6.1 Public widget eligibility

All public widget responses must satisfy:

```text
testimonial.status = 'PUBLISHED'
AND testimonial.public_display_consent = TRUE
AND testimonial.consent_renewal_required = FALSE
AND testimonial.deleted_at IS NULL
AND space.deleted_at IS NULL
AND space.status IN ('ACTIVE', 'PAUSED')
```

Source filtering:

```text
source_mode = 'SPACES'
  → testimonial.space_id IN (SELECT space_id FROM widget_space WHERE widget_id = :id)

source_mode = 'CURATED'
  → testimonial.id IN (SELECT testimonial_id FROM widget_testimonial WHERE widget_id = :id)
```

Curated selection is not an authorization override. If a curated testimonial is deleted, hidden, unconsented, or awaiting re-consent, it is omitted; the widget renders the remaining items.

Public payload fields only: testimonial `id`, `content`, `rating`, `contributor_name`, `company_name`, `job_title`, avatar URL (if `config.showAvatar` and file `READY`), `submitted_at` date. Never `contributor_email`, consent timestamps, internal hashes, space IDs, or moderation flags.

### 6.2 Plan limit checks

| Limit | Count |
|---|---|
| Spaces | `COUNT(space) WHERE workspace_id = :ws AND deleted_at IS NULL` |
| Testimonials per space | `COUNT(testimonial) WHERE space_id = :space AND deleted_at IS NULL` |

- `PENDING`, `PUBLISHED`, and `HIDDEN` all count; soft-deleted rows do not.
- Creating a space requires `space_count < plan.max_spaces`.
- Submitting a testimonial requires `testimonial_count < plan.max_testimonials_per_space` and `space.status = 'ACTIVE'`.
- Enforcement runs inside a transaction that locks the workspace's subscription row (`SELECT … FOR UPDATE` on MySQL/PostgreSQL) so concurrent requests cannot both take the last slot. SQLite serializes writers and relies on `BEGIN IMMEDIATE`.
- Plan changes never delete data. If usage exceeds a downgraded plan, existing rows remain readable; new creation is blocked.

### 6.3 Soft-delete visibility

- All tenant-scoped reads use `objects` (or an explicit `deleted_at IS NULL`).
- Restore endpoints use `all_objects` and re-check plan limits before clearing `deleted_at`.
- Public slug, widget key, and membership uniqueness include soft-deleted rows; a restore cannot collide with a new row.

---

## 7. Scenario walkthrough

Two users, one workspace each, two spaces each, fifteen testimonials.

### 7.1 Users and tenancy

`user`

| id | email | email_normalized | email_verified_at | timezone |
|---|---|---|---|---|
| `0192f3c1-…-a1` | amina@acme.test | amina@acme.test | 2026-12-01T08:12Z | `Asia/Dhaka` |
| `0192f3c1-…-c4` | Rafi@Beta.test | rafi@beta.test | 2026-12-03T10:44Z | `Asia/Dhaka` |

`workspace` + `workspace_membership`

| workspace | slug | membership | role |
|---|---|---|---|
| `w_acme` | `acme-studio` | `u_amina` | `OWNER` |
| `w_beta` | `beta-labs` | `u_rafi` | `OWNER` |

`plan` / `plan_price` / `subscription`

| workspace | plan | price | status | period end | cancel at end |
|---|---|---|---|---|---|
| `w_acme` | FREE | — | ACTIVE | — | false |
| `w_beta` | PRO | USD 999/month | ACTIVE | 2027-01-03 | true |

### 7.2 Spaces

| id | workspace | name | public_slug | status | frozen |
|---|---|---|---|---|---|
| `s_acme_cs` | `w_acme` | Customer Stories | `customer-stories-a8f31` | ACTIVE | 12-01 |
| `s_acme_wf` | `w_acme` | Website Feedback | `website-feedback-2c9d1` | DRAFT | — |
| `s_beta_cr` | `w_beta` | Client Reviews | `client-reviews-7b2e4` | ACTIVE | 12-03 |
| `s_beta_ws` | `w_beta` | Workshop Feedback | `workshop-feedback-9f0c3` | PAUSED | 12-04 |

Limits: Acme is at 2/3 spaces; Beta is at 2/25. Both spaces are within `100` (Free) / `1000` (Pro) testimonials.

### 7.3 Form fields (Customer Stories, partial)

| field_key | system_key | type | required | enabled | options |
|---|---|---|---|---|---|
| `full_name` | `full_name` | TEXT | yes | yes | — |
| `email` | `email` | EMAIL | yes | yes | — |
| `content` | `content` | LONG_TEXT | yes | yes | — |
| `company` | `company` | TEXT | no | yes | — |
| `rating` | `rating` | RATING | no | yes | `{"min":1,"max":5}` |
| `q_result` | — | LONG_TEXT | no | yes | — |
| `q_role` | — | CHOICE | no | yes | `{"choices":[{"key":"founder","label":"Founder"},{"key":"marketer","label":"Marketer"}]}` |

Every space starts with the nine system rows (three enabled/required, six disabled optional); custom fields are added by the owner.

### 7.4 Testimonials

| id | space | contributor | rating | public consent | status | fav | WoL | submitted |
|---|---|---|---|---|---|---|---|---|
| `t_acme_1` | Customer Stories | Nadia Karim | 5 | true | PUBLISHED | true | true | 12-02 |
| `t_acme_2` | Customer Stories | Omar Hossain | 4 | true | PENDING (re-consent) | false | false | 12-02 |
| `t_acme_3` | Customer Stories | Sana Chowdhury | — | true | HIDDEN | false | false | 12-03 |
| `t_acme_4` | Customer Stories | Imran Ali | 5 | **false** | PENDING | true | false | 12-03 |
| `t_acme_5` | Customer Stories | Priya Das | 5 | true | PUBLISHED | false | true | 12-04 |
| `t_acme_6` | Website Feedback | Tanvir Ahmed | 4 | true | PENDING | false | false | 12-02 |
| `t_acme_7` | Website Feedback | Meghna Roy | 5 | true | PENDING | false | false | 12-03 |
| `t_acme_8` | Website Feedback | Farhan Kabir | — | false | PENDING | false | false | 12-03 |
| `t_beta_1` | Client Reviews | Nadia Karim | 5 | true | PUBLISHED | true | true | 12-04 |
| `t_beta_2` | Client Reviews | Rashed Khan | 4 | true | PUBLISHED | false | false | 12-04 |
| `t_beta_3` | Client Reviews | Lina Haque | 5 | true | PENDING | false | false | 12-05 |
| `t_beta_4` | Client Reviews | Mahir Chowdhury | 5 | true | PUBLISHED | false | true | 12-05 |
| `t_beta_5` | Client Reviews | Nusrat Jahan | — | true | HIDDEN | false | false | 12-05 |
| `t_beta_6` | Workshop Feedback | Sabrina Islam | 5 | true | PUBLISHED | false | false | 12-04 |
| `t_beta_7` | Workshop Feedback | Arif Mahmud | 4 | true | PUBLISHED | false | false | 12-04 |

Observations:

- `t_acme_4` is favorited but has no public-display consent; it can never be published or added to a widget.
- `t_acme_2` was published, then a material attribution edit set `consent_renewal_required = true`; it is excluded from widgets until re-consent.
- `t_beta_6`/`t_beta_7` belong to a `PAUSED` space: they accept no new submissions but remain widget-eligible.
- `t_acme_3` and `t_beta_5` are `HIDDEN`, so they are absent from public output but retained for the inbox.
- `t_acme_1` and `t_beta_1` share `nadia@example.com` across workspaces; `email_normalized` is indexed but not unique, so both exist.

### 7.5 Custom answers and revisions

`testimonial_answer` (sample)

| testimonial_id | field_id | value_text |
|---|---|---|
| `t_acme_1` | `q_result` | We cut onboarding time by 40%. |
| `t_acme_1` | `q_role` | founder |
| `t_acme_2` | `q_result` | Support replies in minutes now. |

`testimonial_revision` (sample)

| testimonial_id | rev | change_type | is_material | edited_by | note |
|---|---|---|---|---|---|
| `t_acme_2` | 1 | SUBMISSION | false | — | Original submission |
| `t_acme_2` | 2 | CONTENT | false | `u_amina` | Typo fix |
| `t_acme_2` | 3 | ATTRIBUTION | **true** | `u_amina` | Added job title |

Revision 3 is why `t_acme_2` is back in `PENDING` and excluded from widgets.

### 7.6 Widgets

`widget`

| id | workspace | name | public_key | source | active |
|---|---|---|---|---|---|
| `w_acme_home` | `w_acme` | Homepage grid | `wk_7Qm2…` | SPACES | true |
| `w_acme_pricing` | `w_acme` | Pricing carousel | `wk_P4xR…` | CURATED | true |
| `w_beta_wall` | `w_beta` | Client wall | `wk_Z9tL…` | SPACES | false |

`widget_space` / `widget_testimonial`

| widget | selection |
|---|---|
| `w_acme_home` | space `s_acme_cs` |
| `w_acme_pricing` | `t_acme_1` (pos 1), `t_acme_5` (pos 2) |
| `w_beta_wall` | spaces `s_beta_cr`, `s_beta_ws` |

Public results:

| Widget | Testimonials returned |
|---|---|
| `w_acme_home` | `t_acme_1`, `t_acme_5` |
| `w_acme_pricing` | `t_acme_1`, `t_acme_5` |
| `w_beta_wall` | `t_beta_1`, `t_beta_2`, `t_beta_4`, `t_beta_6`, `t_beta_7` (inactive widget: not served until activated) |

### 7.7 Files, events, outbox, audit, stats

`file_asset`

| id | workspace | purpose | storage_key | status |
|---|---|---|---|---|
| `fa_1` | `w_acme` | TESTIMONIAL_AVATAR | `w_acme/avatars/9f2c.webp` | READY |
| `fa_2` | `w_acme` | SPACE_LOGO | `w_acme/logos/acme.svg` | READY |
| `fa_3` | `w_beta` | TESTIMONIAL_AVATAR | `w_beta/avatars/4be1.jpg` | QUARANTINED |

`stripe_webhook_event`

| event | type | status |
|---|---|---|
| `evt_1Pq…` | `checkout.session.completed` | PROCESSED |
| `evt_1Pr…` | `customer.subscription.updated` | PROCESSED |
| `evt_1Ps…` | `invoice.paid` | PROCESSED |
| `evt_1Pt…` | `invoice.payment_failed` | FAILED (3 attempts) |

`email_outbox`

| template | recipient | status |
|---|---|---|
| `email_verified` | amina@acme.test | SENT |
| `testimonial_received` | amina@acme.test | SENT |
| `testimonial_received` | rafi@beta.test | SENT |
| `subscription_upgraded` | rafi@beta.test | SENT |
| `payment_failed` | rafi@beta.test | FAILED (5 attempts) |

`audit_log`

| action | actor | entity |
|---|---|---|
| `user.registered` | — | user |
| `workspace.created` | `u_amina` | workspace |
| `space.slug_frozen` | `u_amina` | space |
| `testimonial.published` | `u_amina` | testimonial |
| `testimonial.reconsent_required` | `u_amina` | testimonial |
| `subscription.updated` | — (STRIPE) | subscription |

`space_daily_stat` (Customer Stories)

| stat_date | submissions | rating_sum | rating_count | distinct_contributors |
|---|---|---|---|---|
| 2026-12-02 | 2 | 9 | 2 | 2 |
| 2026-12-03 | 2 | 5 | 1 | 2 |
| 2026-12-04 | 1 | 5 | 1 | 1 |

A soft-deleted testimonial disappears from recomputed stats on the next pass; publication/hidden counts are read live, not stored per day.

---

## 8. Deletion and retention

### 8.1 Entity lifecycle

| Entity | Soft delete | Immediate effect | Purge at 30 days |
|---|---|---|---|
| `testimonial` | `deleted_at` | Excluded from lists, widgets, quota | Row, answers, revisions, avatar object |
| `space` | `deleted_at` | Excluded; widgets lose its testimonials | Space, form fields, testimonials, join rows, logo object |
| `widget` | `deleted_at` | Public key stops resolving | Widget and join rows |
| `workspace` | `deleted_at` | Hidden; subscription canceled | Memberships, spaces, testimonials, files, storage |
| `user` | `deleted_at`, `is_active=false` | Cannot sign in | User row; memberships cascade-removed |
| `file_asset` | `deleted_at` | Not served | Storage object, then row |

### 8.2 Rules

1. Soft delete releases plan quota immediately. Restore within 30 days re-checks the current limit and fails if the workspace/space is full.
2. Deleting a user who is the sole `OWNER` requires either transferring ownership (Phase 2) or explicitly deleting the workspace; MVP blocks with an actionable message rather than orphaning the tenant.
3. Purge runs as an idempotent background job, child → parent, and writes a final `workspace.purged`/`testimonial.purged` audit entry with a system actor.
4. Storage deletion is retried on failure; a failed object delete leaves the `file_asset` row for the next attempt.
5. Retained beyond tenant purge: `audit_log` (metadata only), `stripe_webhook_event` (180 days), and Stripe-side invoice history. `subscription` rows are removed with the workspace because Stripe remains the billing source of truth.
6. `submitted_ip_hash` and `submitted_user_agent` are nulled by a daily scrub job at `abuse_data_expires_at` (90 days), independent of the testimonial.
7. `email_outbox` recipient data is scrubbed (`to_email = 'redacted@invalid'`, `context = '{}'`) or the row is deleted after 30 days; `SENT`/`FAILED` status counts may remain.

### 8.3 Referential actions

| Relationship | Action |
|---|---|
| `workspace → space` | `PROTECT` |
| `space → testimonial` | `PROTECT` |
| `space → space_form_field` | `CASCADE` |
| `testimonial → testimonial_answer` | `CASCADE` |
| `testimonial_answer → space_form_field` | `PROTECT` |
| `testimonial → testimonial_revision` | `CASCADE` |
| `widget → widget_space` / `widget_testimonial` | `CASCADE` (widget side) |
| `widget_space → space` / `widget_testimonial → testimonial` | `CASCADE` |
| `plan → plan_price` | `CASCADE` |
| `plan → subscription` | `PROTECT` |
| `plan_price → subscription` | `PROTECT` |
| `workspace → subscription` | `PROTECT` |
| `workspace → membership` | `CASCADE` |
| `user → membership` | `CASCADE` |
| `workspace → file_asset` | `PROTECT` |
| `testimonial.avatar_file_id`, `space.logo_file_id` | `SET NULL` |
| `workspace → audit_log` | `SET NULL` |
| `workspace/user → email_outbox` | `SET NULL` |
| `space → space_daily_stat` | `CASCADE` |

---

## 9. Background jobs

| Job | Cadence | Work | Guardrail |
|---|---|---|---|
| Email dispatcher | Every 60s (`EMAIL_DISPATCH_INTERVAL_SECONDS`) | Claim due `PENDING` rows, send, update status/attempts | Atomic claim; stale-lock reclaim after 10 min |
| Analytics refresh | Every 10 min (`ANALYTICS_REFRESH_MINUTES`) | Recompute `space_daily_stat` for today + yesterday | Idempotent upsert |
| Analytics nightly | Daily 00:15 UTC | Recompute the previous 2 days and verify gaps | Backfill command for ranges |
| Soft-delete purge | Daily 03:00 UTC | Purge rows past 30 days, children first, then storage | Idempotent; one audit per purge |
| Abuse-data scrub | Daily 03:30 UTC | Null IP hash/UA where `abuse_data_expires_at <= now` | Idempotent |
| Webhook payload purge | Daily 04:00 UTC | Replace `payload` with `{}` after 180 days (column is NOT NULL) | Keeps event metadata |
| Email retention | Daily 04:15 UTC | After 30 days, set `to_email = 'redacted@invalid'` and `context = '{}'`, or delete rows | Keeps status counts |
| Audit retention | Monthly | Purge rows older than 12 months | Billing rows exported first if required |
| Orphan file cleanup | Weekly | `file_asset` with no referencing row for 7 days | Re-checks references before delete |

All jobs are safe to run concurrently and record failures in application logs, not in `audit_log`.

---

## 10. Django mapping (implementation guidance only)

No code is defined here; this section maps tables to app boundaries so migrations start in the right place.

| Django app | Models |
|---|---|
| `accounts` | `User` (`AUTH_USER_MODEL`), custom manager |
| `workspaces` | `Workspace`, `WorkspaceMembership` |
| `billing` | `Plan`, `PlanPrice`, `Subscription`, `StripeWebhookEvent` |
| `spaces` | `Space`, `SpaceFormField` |
| `testimonials` | `Testimonial`, `TestimonialAnswer`, `TestimonialRevision` |
| `widgets` | `Widget`, `WidgetSpace`, `WidgetTestimonial` |
| `files` | `FileAsset` |
| `operations` | `AuditLog`, `EmailOutbox`, `SpaceDailyStat` |

Implementation rules:

- Create `accounts.User` before the first migration; changing `AUTH_USER_MODEL` after production data exists is expensive.
- Use one `new_uuid()` helper returning UUIDv7; set it as `default` on every PK.
- Define `CheckConstraint`s exactly as listed; Django 6.0 supports them on SQLite, MySQL 8.0, and PostgreSQL.
- Use `models.PROTECT`/`CASCADE`/`SET NULL` as specified. Do not add `CASCADE` to tenant boundaries for convenience.
- Seed the nine system `SpaceFormField` rows in the space-creation service (or a `post_save` transaction), not in a data migration per space.
- Keep default managers soft-delete-aware; expose `all_objects` explicitly.
- Store `contributor_email_normalized`, `slug`, and `email_normalized` already lowercased at the service boundary; do not rely on database collation.
- Validate JSON shapes with serializers, not model `clean()` alone, because API and admin writes must share the same rules.
- Do not add a generic `owner_type/owner_id`; add a typed FK when a new consumer of `file_asset` appears.
- Do not add raw analytics events in MVP; extend `space_daily_stat` or add a dedicated aggregate table when view tracking is approved.

---

## 11. Deferred to Phase 2 (seams already exist)

| Capability | Current seam |
|---|---|
| Team invites and roles UI | `workspace_membership.role` already supports five roles |
| Multiple workspaces per user | Membership table supports it; MVP service limits creation |
| Custom domains / white-label | `workspace.slug`, `space.public_slug`, `theme_config` |
| Slug history and redirects | `space.public_slug` is stable; add `space_slug_history` if renaming is required |
| Wall of Love public page | `testimonial.is_wall_of_love` |
| Video testimonials | New `testimonial_media` table linked to `file_asset` |
| Widget impression analytics | New `widget_daily_stat` (not a generic event table) |
| AI summaries/rewrites | New `testimonial_ai_suggestion` table; revisions and consent rules still apply |
| Commerce/CRM integrations | New integration-credential table scoped to workspace |
| Consent event sourcing | Current booleans/timestamps/version/hash cover MVP; append-only consent events can be added |
| Account export | Read-only job over the same tables; no schema change |
| Full-text inbox search | Add engine-appropriate index/search table when `LIKE` becomes insufficient |

---

## 12. Open product decisions that do not change this schema

From PRD §35, still requiring business input:

- Launch currency and tax handling (`plan_price.currency` / `stripe_price_id` ready for either).
- Whether a trial or grace period is offered (`TRIALING`/`PAST_DUE` statuses already exist).
- Exact consent wording and versioning cadence (`consent_policy_version` stores the version).
- Free-plan widget branding/attribution (a rendering rule, not a column).
- SEO indexing of public space pages (a `space` setting can be added without structural change).
- Email and hosting providers (outbox and storage abstractions are provider-agnostic).
- Retention period confirmation (30 days soft delete, 90 days abuse data, 180 days webhook payloads, 12 months audit, 30 days email are the proposed defaults).

---

## 13. Definition of done for the data layer

1. All 19 tables exist with the listed columns, nullability, defaults, checks, and indexes.
2. `AUTH_USER_MODEL` points to `accounts.User`; no migrations ran before it.
3. UUIDv7 generation is centralized; no table uses an auto-increment public ID.
4. Seed data creates `FREE` (3/100) and `PRO` (25/1000) plans.
5. A new signup atomically creates the user, workspace, OWNER membership, and FREE subscription.
6. A new space seeds its nine system fields.
7. The widget eligibility predicate is implemented as one reusable queryset and covered by tests for consent, re-consent, hidden, deleted, archived, and paused cases.
8. Plan limits are enforced under concurrency on MySQL and PostgreSQL.
9. Soft-delete managers are the default; purge respects the 30-day window.
10. Email enqueue and business writes share one transaction; the dispatcher interval is configurable and defaults to 60 seconds.
11. `space_daily_stat` recomputation is idempotent and covered by a late-submission and a deletion test.
12. Cross-tenant access tests return non-revealing 404s for every tenant-owned detail route.
