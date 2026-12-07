# TestimonialHub — Agreed Data Model Specification

**Document status:** Agreed via interactive design interview  
**Source specification:** [Tailored_Testimonial_SaaS_PRD_SRS_With_Django.md](./Tailored_Testimonial_SaaS_PRD_SRS_With_Django.md)  
**Target database engines:** SQLite (local/dev), MySQL 8+, PostgreSQL (recommended production default)

---

## 1. Agreed Design Decisions

All structural decisions below were agreed upon step-by-step before writing any implementation code:

1. **Tenant & Ownership Boundary:** Every user receives one default `Workspace` on registration with `Role = Owner` in `workspace_members`. Workspaces isolate `spaces`, `widgets`, `subscriptions`, `files`, and `audit_logs`, enabling future multi-member teams (`Admin`, `Editor`, `Viewer`, `BillingManager`) without schema changes.
2. **User Identity & Primary Keys:** Email-first custom `User` (`USERNAME_FIELD = 'email'`) with portable `normalized_email` uniqueness, `email_confirmed` verification tracking, and `UUIDField` (`GUID`) primary keys across all domain tables to avoid sequential ID exposure.
3. **Space Form Configuration & Custom Answers:** Fully normalized `space_form_fields` and `testimonial_custom_answers` child tables. `space_form_fields` supports soft-retirement (`is_archived`) and `testimonial_custom_answers` snapshots `field_key_snapshot`, `question_label_snapshot`, and `field_type_snapshot` (`ON DELETE SET NULL` on `field_id`) so editing or retiring a question never corrupts historical answers.
4. **Testimonial Lifecycle, Soft-Delete & Quota Counting:** Status lifecycle (`Pending`, `Published`, `Hidden`), independent `is_favorite` and `is_wall_of_love` flags, immutable consent timestamps (`public_display_consent_at_utc`, `social_sharing_consent_at_utc`), and soft-delete via `deleted_at_utc`. Active Space quota counts `WHERE space_id = ? AND deleted_at_utc IS NULL` (soft-deleted records are excluded from inbox, widgets, and quota). `Published` requires `public_display_consent = true` and `deleted_at_utc IS NULL`.
5. **Uploaded Files & Media:** Dedicated `files` table tracking `workspace_id`, `object_key`, `content_type`, and `size_bytes`, referenced via direct nullable FKs (`testimonials.profile_image_file_id` and `spaces.logo_file_id`) for strict referential integrity.
6. **Embeddable Widgets & Selection:** `widgets` + `widget_spaces` (many-to-many) + `widget_testimonials` (explicit curated selection & `sort_order` when `selection_mode = 'CURATED'`). Public delivery uses a revocable/rotatable random `public_key` and never exposes `contributor_email`.
7. **Plans, Subscriptions & Webhook Idempotency:** Seeded `plans` table (`FREE`, `PRO`), 1:1 `subscriptions` per workspace (`workspace_id` unique), and `stripe_webhook_events` deduplicated on `provider_event_id`. Effective entitlements are computed from `(plan, status)`: `Active`/`Trialing` grants subscribed plan limits, while `Free`/`Canceled`/`Incomplete` reverts to `FREE` limits without deleting existing data.
8. **Audit Logging & Post-Consent Edits:** `audit_logs` captures billing transitions, deletions, and moderation/content edits, while `testimonials` tracks `edited_at_utc`, `edited_by_user_id`, and `requires_consent_renewal` without altering original consent timestamps.
9. **Visual Theme & Widget Styling:** Typed SQL columns for behavior/query attributes (`theme_preset`, `thank_you_message` on `spaces`; `layout`, `selection_mode`, `sort_order`, `max_items`, `show_rating`, `show_avatar` on `widgets`) paired with serializer-validated CSS token `JSONField`s (`theme_config_json`, `style_config_json`).

---

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ WORKSPACES : owns
    USERS ||--o{ WORKSPACE_MEMBERS : joins
    WORKSPACES ||--o{ WORKSPACE_MEMBERS : has
    WORKSPACES ||--|| SUBSCRIPTIONS : holds
    PLANS ||--o{ SUBSCRIPTIONS : defines
    WORKSPACES ||--o{ SPACES : contains
    WORKSPACES ||--o{ FILES : stores
    WORKSPACES ||--o{ WIDGETS : owns
    WORKSPACES ||--o{ AUDIT_LOGS : records
    USERS ||--o{ AUDIT_LOGS : triggers

    FILES ||--o{ SPACES : logo_for
    FILES ||--o{ TESTIMONIALS : avatar_for

    SPACES ||--o{ SPACE_FORM_FIELDS : configures
    SPACES ||--o{ TESTIMONIALS : collects
    USERS ||--o{ TESTIMONIALS : edits

    TESTIMONIALS ||--o{ TESTIMONIAL_CUSTOM_ANSWERS : answers
    SPACE_FORM_FIELDS ||--o{ TESTIMONIAL_CUSTOM_ANSWERS : answered_by

    WIDGETS ||--o{ WIDGET_SPACES : pulls_from
    SPACES ||--o{ WIDGET_SPACES : included_in

    WIDGETS ||--o{ WIDGET_TESTIMONIALS : curates
    TESTIMONIALS ||--o{ WIDGET_TESTIMONIALS : featured_in

    USERS {
        uuid id PK
        string email
        string normalized_email UK
        string full_name
        boolean email_confirmed
        datetime email_confirmed_at_utc
        boolean is_active
        datetime created_at_utc
    }

    WORKSPACES {
        uuid id PK
        uuid owner_user_id FK
        string name
        string slug UK
        boolean is_active
        datetime created_at_utc
    }

    WORKSPACE_MEMBERS {
        uuid id PK
        uuid workspace_id FK
        uuid user_id FK
        string role
        datetime joined_at_utc
    }

    PLANS {
        uuid id PK
        string code UK
        string name
        int monthly_price_minor
        string currency_code
        string stripe_price_id
        int max_spaces
        int max_testimonials_per_space
        boolean is_active
    }

    SUBSCRIPTIONS {
        uuid id PK
        uuid workspace_id UK
        uuid plan_id FK
        string provider
        string provider_customer_id
        string provider_subscription_id UK
        string status
        boolean cancel_at_period_end
        datetime current_period_end_utc
    }

    STRIPE_WEBHOOK_EVENTS {
        uuid id PK
        string provider_event_id UK
        string event_type
        string processing_status
        datetime received_at_utc
        datetime processed_at_utc
    }

    FILES {
        uuid id PK
        uuid workspace_id FK
        string object_key UK
        string content_type
        bigint size_bytes
        datetime created_at_utc
    }

    SPACES {
        uuid id PK
        uuid workspace_id FK
        uuid logo_file_id FK
        string name
        string title
        string subtitle
        string public_slug UK
        string status
        boolean rating_enabled
        int rating_min
        int rating_max
        string theme_preset
        string thank_you_message
        json theme_config_json
    }

    SPACE_FORM_FIELDS {
        uuid id PK
        uuid space_id FK
        string field_key
        string label
        string field_type
        boolean is_built_in
        boolean is_enabled
        boolean is_required
        int sort_order
        boolean is_archived
    }

    TESTIMONIALS {
        uuid id PK
        uuid space_id FK
        uuid profile_image_file_id FK
        uuid edited_by_user_id FK
        string contributor_name
        string contributor_email
        string content
        int rating
        boolean public_display_consent
        datetime public_display_consent_at_utc
        boolean social_sharing_consent
        string status
        boolean is_favorite
        boolean is_wall_of_love
        boolean requires_consent_renewal
        datetime deleted_at_utc
    }

    TESTIMONIAL_CUSTOM_ANSWERS {
        uuid id PK
        uuid testimonial_id FK
        uuid field_id FK
        string field_key_snapshot
        string question_label_snapshot
        string answer_text
    }

    WIDGETS {
        uuid id PK
        uuid workspace_id FK
        string name
        string public_key UK
        string selection_mode
        string layout
        string sort_order
        int max_items
        boolean show_rating
        boolean show_avatar
        json style_config_json
        boolean is_active
    }

    WIDGET_SPACES {
        uuid id PK
        uuid widget_id FK
        uuid space_id FK
    }

    WIDGET_TESTIMONIALS {
        uuid id PK
        uuid widget_id FK
        uuid testimonial_id FK
        int sort_order
    }

    AUDIT_LOGS {
        uuid id PK
        uuid workspace_id FK
        uuid actor_user_id FK
        string action
        string entity_type
        uuid entity_id
        datetime occurred_at_utc
        json metadata_json
    }
```

---

## 3. Complete Entity Specifications

### 3.1 `users` (Django app: `accounts`)
Custom user model replacing the starter `AbstractUser` (`AUTH_USER_MODEL = 'accounts.User'`).

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | Never sequential |
| `email` | `VARCHAR(254)` | `NOT NULL` | Display / original-case email |
| `normalized_email` | `VARCHAR(254)` | `UNIQUE`, `NOT NULL` | `email.strip().lower()` for portable uniqueness |
| `password` | `VARCHAR(128)` | `NOT NULL` | Managed by Django password hashers |
| `full_name` | `VARCHAR(150)` | `NOT NULL`, default `""` | User display name |
| `email_confirmed` | `BOOLEAN` | `NOT NULL`, default `false` | Required before full dashboard access |
| `email_confirmed_at_utc` | `DATETIME` | `NULL` | UTC timestamp of email verification |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `true` | Django auth flag |
| `is_staff` | `BOOLEAN` | `NOT NULL`, default `false` | Django admin flag |
| `is_superuser` | `BOOLEAN` | `NOT NULL`, default `false` | Django permissions mixin |
| `last_login` | `DATETIME` | `NULL` | Managed by Django auth |
| `created_at_utc` | `DATETIME` | `NOT NULL`, auto-now-add | UTC |
| `updated_at_utc` | `DATETIME` | `NOT NULL`, auto-now | UTC |

---

### 3.2 `workspaces` (Django app: `workspaces`)

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | Tenant boundary ID |
| `owner_user_id` | `UUID` | `FK -> users.id`, `ON DELETE PROTECT` | Primary billing/account owner |
| `name` | `VARCHAR(120)` | `NOT NULL` | Business / studio / agency name |
| `slug` | `VARCHAR(140)` | `UNIQUE`, `NOT NULL` | Unique URL-safe workspace identifier |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `true` | Soft workspace deactivation flag |
| `created_at_utc` | `DATETIME` | `NOT NULL` | UTC |
| `updated_at_utc` | `DATETIME` | `NOT NULL` | UTC |

---

### 3.3 `workspace_members` (Django app: `workspaces`)

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | |
| `workspace_id` | `UUID` | `FK -> workspaces.id`, `ON DELETE CASCADE` | |
| `user_id` | `UUID` | `FK -> users.id`, `ON DELETE CASCADE` | |
| `role` | `VARCHAR(32)` | `NOT NULL`, default `'Owner'` | Enum: `Owner` (MVP), future: `Admin`, `Editor`, `Viewer`, `BillingManager` |
| `joined_at_utc` | `DATETIME` | `NOT NULL` | UTC |

- **Unique Constraint:** `(workspace_id, user_id)`

---

### 3.4 `plans` (Django app: `billing`)

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | |
| `code` | `VARCHAR(32)` | `UNIQUE`, `NOT NULL` | `'FREE'`, `'PRO'` |
| `name` | `VARCHAR(80)` | `NOT NULL` | `'Free'`, `'Pro'` |
| `monthly_price_minor` | `INTEGER` | `NOT NULL`, `>= 0` | Minor currency units (e.g., cents) |
| `currency_code` | `CHAR(3)` | `NOT NULL`, default `'USD'` | ISO-4217 currency code |
| `stripe_price_id` | `VARCHAR(120)` | `NULL` | Null for `FREE`; server-side Stripe Price ID for `PRO` |
| `max_spaces` | `INTEGER` | `NOT NULL`, `> 0` | `3` (Free), `25` (Pro) |
| `max_testimonials_per_space` | `INTEGER` | `NOT NULL`, `> 0` | `100` (Free), `1000` (Pro) |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `true` | |
| `created_at_utc` | `DATETIME` | `NOT NULL` | UTC |
| `updated_at_utc` | `DATETIME` | `NOT NULL` | UTC |

---

### 3.5 `subscriptions` (Django app: `billing`)

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | |
| `workspace_id` | `UUID` | `FK -> workspaces.id`, `UNIQUE`, `ON DELETE CASCADE` | 1:1 with Workspace in MVP |
| `plan_id` | `UUID` | `FK -> plans.id`, `ON DELETE PROTECT` | Current/last subscribed plan |
| `provider` | `VARCHAR(32)` | `NOT NULL`, default `'stripe'` | Payment provider |
| `provider_customer_id` | `VARCHAR(120)` | `NULL`, indexed | Stripe Customer ID (`cus_...`) |
| `provider_subscription_id` | `VARCHAR(120)` | `NULL`, unique when non-null | Stripe Subscription ID (`sub_...`) |
| `status` | `VARCHAR(32)` | `NOT NULL`, default `'Free'` | `Free`, `Pending`, `Trialing`, `Active`, `PastDue`, `Canceled`, `Incomplete` |
| `current_period_start_utc` | `DATETIME` | `NULL` | UTC |
| `current_period_end_utc` | `DATETIME` | `NULL` | UTC |
| `cancel_at_period_end` | `BOOLEAN` | `NOT NULL`, default `false` | |
| `updated_at_utc` | `DATETIME` | `NOT NULL` | UTC |

**Entitlement Resolution Rule:**  
If `status IN ('Active', 'Trialing')`, enforce `plan.max_spaces` and `plan.max_testimonials_per_space`. Otherwise (`Free`, `Pending`, `Canceled`, `Incomplete`, or expired `PastDue` policy), enforce `FREE` plan limits without deleting existing data.

---

### 3.6 `stripe_webhook_events` (Django app: `billing`)

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | |
| `provider_event_id` | `VARCHAR(120)` | `UNIQUE`, `NOT NULL` | Stripe `evt_...` ID for idempotency |
| `event_type` | `VARCHAR(120)` | `NOT NULL` | e.g. `checkout.session.completed` |
| `processing_status` | `VARCHAR(32)` | `NOT NULL` | `Received`, `Processed`, `Ignored`, `Failed` |
| `received_at_utc` | `DATETIME` | `NOT NULL` | UTC |
| `processed_at_utc` | `DATETIME` | `NULL` | UTC |
| `error_summary` | `TEXT` | `NULL` | Sanitized error diagnostic (no secrets) |

---

### 3.7 `files` (Django app: `storage` / `core`)

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | |
| `workspace_id` | `UUID` | `FK -> workspaces.id`, `ON DELETE CASCADE` | Tenant isolation for storage assets |
| `object_key` | `VARCHAR(512)` | `UNIQUE`, `NOT NULL` | Path/key in S3 / Azure Blob / local media |
| `content_type` | `VARCHAR(120)` | `NOT NULL` | Validated MIME type (`image/jpeg`, `image/png`, `image/webp`) |
| `size_bytes` | `BIGINT` | `NOT NULL`, `> 0` | Enforced against upload max size |
| `created_at_utc` | `DATETIME` | `NOT NULL` | UTC |

---

### 3.8 `spaces` (Django app: `spaces`)

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | |
| `workspace_id` | `UUID` | `FK -> workspaces.id`, `ON DELETE CASCADE` | |
| `logo_file_id` | `UUID` | `FK -> files.id`, `ON DELETE SET NULL`, `NULL` | Optional Space branding logo |
| `name` | `VARCHAR(120)` | `NOT NULL` | Internal dashboard label |
| `title` | `VARCHAR(200)` | `NOT NULL` | Public page headline |
| `subtitle` | `VARCHAR(500)` | `NOT NULL`, default `""` | Public prompt / intro copy |
| `description` | `TEXT` | `NOT NULL`, default `""` | Optional longer instructions |
| `public_slug` | `VARCHAR(120)` | `UNIQUE`, `NOT NULL` | Public URL slug (no sequential IDs) |
| `status` | `VARCHAR(32)` | `NOT NULL`, default `'Active'` | `Active`, `Paused`, `Archived` |
| `rating_enabled` | `BOOLEAN` | `NOT NULL`, default `true` | Show/hide rating control |
| `rating_min` | `SMALLINT` | `NOT NULL`, default `1` | Minimum rating scale |
| `rating_max` | `SMALLINT` | `NOT NULL`, default `5` | Maximum rating scale (`rating_max >= rating_min`) |
| `theme_preset` | `VARCHAR(64)` | `NOT NULL`, default `'clean-light'` | Predefined theme identifier |
| `thank_you_message` | `VARCHAR(500)` | `NOT NULL`, default `'Thank you for sharing your experience!'` | Post-submission confirmation copy |
| `theme_config_json` | `JSON` | `NOT NULL`, default `{}` | Visual tokens (`primaryColor`, `bgColor`, `textColor`, `successBadge`) |
| `created_at_utc` | `DATETIME` | `NOT NULL` | UTC |
| `updated_at_utc` | `DATETIME` | `NOT NULL` | UTC |

---

### 3.9 `space_form_fields` (Django app: `spaces`)
Normalized configuration for optional built-in fields (`company_name`, `job_title`, `website_url`, `social_links`, `profile_photo`) and custom questions (`short_text`, `long_text`, `url`, `single_choice`). Core mandatory fields (`full_name`, `email`, `content`) are always required on public submissions.

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | |
| `space_id` | `UUID` | `FK -> spaces.id`, `ON DELETE CASCADE` | |
| `field_key` | `VARCHAR(64)` | `NOT NULL` | e.g., `company_name`, `job_title`, `q_favorite_feature` |
| `label` | `VARCHAR(200)` | `NOT NULL` | Prompt/label displayed on public form |
| `field_type` | `VARCHAR(32)` | `NOT NULL` | `built_in_text`, `built_in_url`, `built_in_photo`, `short_text`, `long_text`, `url`, `single_choice` |
| `is_built_in` | `BOOLEAN` | `NOT NULL`, default `false` | Distinguishes standard optional fields from custom questions |
| `is_enabled` | `BOOLEAN` | `NOT NULL`, default `true` | Visible on public form when `true` |
| `is_required` | `BOOLEAN` | `NOT NULL`, default `false` | Enforced on submission when `is_enabled AND is_required` |
| `sort_order` | `INTEGER` | `NOT NULL`, default `0` | Display ordering |
| `options_json` | `JSON` | `NULL` | Choice list for `single_choice` fields |
| `is_archived` | `BOOLEAN` | `NOT NULL`, default `false` | Soft-retire removed questions while preserving history |
| `created_at_utc` | `DATETIME` | `NOT NULL` | UTC |
| `updated_at_utc` | `DATETIME` | `NOT NULL` | UTC |

- **Unique Constraint:** `(space_id, field_key)`

---

### 3.10 `testimonials` (Django app: `testimonials`)

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | |
| `space_id` | `UUID` | `FK -> spaces.id`, `ON DELETE CASCADE` | Indirectly workspace-scoped via `spaces.workspace_id` |
| `profile_image_file_id` | `UUID` | `FK -> files.id`, `ON DELETE SET NULL`, `NULL` | Optional contributor avatar |
| `edited_by_user_id` | `UUID` | `FK -> users.id`, `ON DELETE SET NULL`, `NULL` | Last moderator who edited content/attribution |
| `contributor_name` | `VARCHAR(150)` | `NOT NULL` | Required on submission |
| `contributor_email` | `VARCHAR(254)` | `NOT NULL` | **Private:** never exposed in public widget payloads |
| `company_name` | `VARCHAR(150)` | `NULL` | Optional built-in field |
| `job_title` | `VARCHAR(150)` | `NULL` | Optional built-in field |
| `website_url` | `VARCHAR(500)` | `NULL` | Optional built-in field |
| `social_links_json` | `JSON` | `NULL` | Optional social profile URL(s), validated at API boundary |
| `content` | `TEXT` | `NOT NULL` | Plain-text testimonial body (sanitized; no executable HTML) |
| `rating` | `SMALLINT` | `NULL` | Validated against `space.rating_min..space.rating_max` when `rating_enabled` |
| `public_display_consent` | `BOOLEAN` | `NOT NULL` | Must be `true` to transition to `Published` |
| `public_display_consent_at_utc` | `DATETIME` | `NULL` | Immutable timestamp when consent was granted |
| `social_sharing_consent` | `BOOLEAN` | `NOT NULL`, default `false` | Independent marketing/social permission |
| `social_sharing_consent_at_utc` | `DATETIME` | `NULL` | Immutable timestamp when social consent was granted |
| `status` | `VARCHAR(32)` | `NOT NULL`, default `'Pending'` | `Pending`, `Published`, `Hidden` |
| `is_favorite` | `BOOLEAN` | `NOT NULL`, default `false` | Independent flag (priority ordering) |
| `is_wall_of_love` | `BOOLEAN` | `NOT NULL`, default `false` | Independent highlight flag |
| `requires_consent_renewal` | `BOOLEAN` | `NOT NULL`, default `false` | Flagged on material post-consent edits |
| `edited_at_utc` | `DATETIME` | `NULL` | UTC timestamp of last owner edit |
| `submitted_at_utc` | `DATETIME` | `NOT NULL` | UTC |
| `updated_at_utc` | `DATETIME` | `NOT NULL` | UTC |
| `deleted_at_utc` | `DATETIME` | `NULL` | Soft delete; excluded from inbox, widgets, and quota |

**Invariants & Check Constraints:**
- `status = 'Published'` is forbidden unless `public_display_consent = true` and `deleted_at_utc IS NULL`.
- Active per-Space quota count = `COUNT(*) WHERE space_id = ? AND deleted_at_utc IS NULL`.

---

### 3.11 `testimonial_custom_answers` (Django app: `testimonials`)

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | |
| `testimonial_id` | `UUID` | `FK -> testimonials.id`, `ON DELETE CASCADE` | |
| `field_id` | `UUID` | `FK -> space_form_fields.id`, `ON DELETE SET NULL`, `NULL` | Null-safe if owner hard-deletes a field definition |
| `field_key_snapshot` | `VARCHAR(64)` | `NOT NULL` | Snapshot at submission time |
| `question_label_snapshot` | `VARCHAR(200)` | `NOT NULL` | Preserves original prompt wording |
| `field_type_snapshot` | `VARCHAR(32)` | `NOT NULL` | `short_text`, `long_text`, `url`, `single_choice` |
| `answer_text` | `TEXT` | `NOT NULL` | Sanitized answer value |
| `created_at_utc` | `DATETIME` | `NOT NULL` | UTC |
| `updated_at_utc` | `DATETIME` | `NOT NULL` | UTC |

- **Unique Constraint:** `(testimonial_id, field_key_snapshot)`

---

### 3.12 `widgets` (Django app: `widgets`)

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | |
| `workspace_id` | `UUID` | `FK -> workspaces.id`, `ON DELETE CASCADE` | |
| `name` | `VARCHAR(120)` | `NOT NULL` | Internal widget name |
| `public_key` | `VARCHAR(64)` | `UNIQUE`, `NOT NULL` | Random non-sequential token (revocable/rotatable) |
| `selection_mode` | `VARCHAR(32)` | `NOT NULL`, default `'ALL_ELIGIBLE'` | `ALL_ELIGIBLE`, `FAVORITES`, `WALL_OF_LOVE`, `CURATED` |
| `layout` | `VARCHAR(32)` | `NOT NULL`, default `'grid'` | `grid`, `masonry`, `carousel`, `list` |
| `sort_order` | `VARCHAR(32)` | `NOT NULL`, default `'favorites_first'` | `favorites_first`, `newest`, `oldest`, `highest_rating` |
| `max_items` | `INTEGER` | `NOT NULL`, default `12` | Bounded positive integer |
| `show_rating` | `BOOLEAN` | `NOT NULL`, default `true` | |
| `show_avatar` | `BOOLEAN` | `NOT NULL`, default `true` | |
| `style_config_json` | `JSON` | `NOT NULL`, default `{}` | Visual tokens (`themeMode`, `bgColor`, `textColor`, `fontPreset`, `cardStyle`, `borderRadius`, `animation`) |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `true` | Disables public delivery when `false` |
| `created_at_utc` | `DATETIME` | `NOT NULL` | UTC |
| `updated_at_utc` | `DATETIME` | `NOT NULL` | UTC |

---

### 3.13 `widget_spaces` (Django app: `widgets`)

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | Django-friendly surrogate PK |
| `widget_id` | `UUID` | `FK -> widgets.id`, `ON DELETE CASCADE` | |
| `space_id` | `UUID` | `FK -> spaces.id`, `ON DELETE CASCADE` | Service layer validates `space.workspace_id == widget.workspace_id` |

- **Unique Constraint:** `(widget_id, space_id)`

---

### 3.14 `widget_testimonials` (Django app: `widgets`)
Used when `widgets.selection_mode = 'CURATED'` to hand-pick and order eligible testimonials.

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | |
| `widget_id` | `UUID` | `FK -> widgets.id`, `ON DELETE CASCADE` | |
| `testimonial_id` | `UUID` | `FK -> testimonials.id`, `ON DELETE CASCADE` | Service layer validates same workspace + published + consented |
| `sort_order` | `INTEGER` | `NOT NULL`, default `0` | Explicit curated ordering |

- **Unique Constraint:** `(widget_id, testimonial_id)`

---

### 3.15 `audit_logs` (Django app: `audit`)

| Column | Type | Constraints / Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid.uuid4` | |
| `workspace_id` | `UUID` | `FK -> workspaces.id`, `ON DELETE SET NULL`, `NULL` | Nullable for system-level events |
| `actor_user_id` | `UUID` | `FK -> users.id`, `ON DELETE SET NULL`, `NULL` | Null for system/webhook actors |
| `action` | `VARCHAR(80)` | `NOT NULL` | e.g. `subscription.upgraded`, `testimonial.edited`, `testimonial.deleted` |
| `entity_type` | `VARCHAR(64)` | `NOT NULL` | e.g. `Subscription`, `Testimonial`, `Space`, `Widget` |
| `entity_id` | `UUID` | `NOT NULL` | Target record UUID |
| `occurred_at_utc` | `DATETIME` | `NOT NULL` | UTC |
| `metadata_json` | `JSON` | `NOT NULL`, default `{}` | Minimal diff/context (never secrets or raw passwords) |

---

## 4. Index Strategy & Cross-Database Portability

### Recommended Indexes
- `users(normalized_email)` — `UNIQUE`
- `workspaces(slug)` — `UNIQUE`
- `workspace_members(workspace_id, user_id)` — `UNIQUE`
- `spaces(public_slug)` — `UNIQUE`
- `spaces(workspace_id, status)` — B-Tree index for dashboard filtering & active-space count checks
- `space_form_fields(space_id, field_key)` — `UNIQUE`
- `space_form_fields(space_id, is_archived, sort_order)` — ordered public form retrieval
- `testimonials(space_id, deleted_at_utc, submitted_at_utc DESC)` — quota counting & default inbox sorting
- `testimonials(space_id, status, deleted_at_utc, submitted_at_utc DESC)` — inbox status tabs & widget eligibility queries
- `testimonials(space_id, is_favorite, deleted_at_utc, submitted_at_utc DESC)` — favorites-first sorting
- `testimonials(space_id, is_wall_of_love, deleted_at_utc)` — Wall of Love queries
- `testimonial_custom_answers(testimonial_id, field_key_snapshot)` — `UNIQUE`
- `widgets(public_key)` — `UNIQUE`
- `widget_spaces(widget_id, space_id)` — `UNIQUE`
- `widget_testimonials(widget_id, testimonial_id)` — `UNIQUE`
- `widget_testimonials(widget_id, sort_order)` — ordered curated widget retrieval
- `subscriptions(workspace_id)` — `UNIQUE`
- `subscriptions(provider_subscription_id)` — unique when non-null (enforce via application + DB conditional unique on PostgreSQL/SQLite, or nullable `UNIQUE` column which permits multiple `NULL`s in SQLite, MySQL, and PostgreSQL!)
- `stripe_webhook_events(provider_event_id)` — `UNIQUE`
- `audit_logs(workspace_id, occurred_at_utc DESC)` — workspace audit timeline

### SQLite / MySQL / PostgreSQL Portability Rules
- **Nullable `UNIQUE` columns:** Standard `UNIQUE` with `NULL` allows multiple `NULL` values across SQLite, MySQL, and PostgreSQL—prefer this over partial `WHERE col IS NOT NULL` unique indexes (which MySQL does not natively support without generated columns).
- **`JSONField`:** Keep `JSONField` strictly for `options_json`, `social_links_json`, `theme_config_json`, `style_config_json`, and `metadata_json`; avoid database-specific JSON path indexing in core ORM queries.
- **UUID Primary Keys:** Django's `models.UUIDField(primary_key=True, default=uuid.uuid4)` maps cleanly to `char(32)` in SQLite/MySQL and native `uuid` in PostgreSQL.
- **Atomic Quota Enforcement:** Wrap Space creation and Testimonial submission inside `transaction.atomic()` using `select_for_update()` on the parent `Workspace` (for Space creation) or `Space` (for Testimonial submission) on PostgreSQL/MySQL, with graceful fallback on SQLite dev databases.

---

## 5. Worked Sample Dataset (2 Users, 4 Spaces, Multiple Testimonials)

### `users`
| id | email | normalized_email | full_name | email_confirmed |
|---|---|---|---|---|
| `u-01` | `Ayesha@AcmeStudio.io` | `ayesha@acmestudio.io` | Ayesha Rahman | `true` |
| `u-02` | `rahim@pixelcraft.agency` | `rahim@pixelcraft.agency` | Rahim Chowdhury | `true` |

### `workspaces` & `workspace_members`
| workspace_id | name | slug | owner_user_id | member_role |
|---|---|---|---|---|
| `ws-01` | Acme Studio | `acme-studio` | `u-01` | `Owner` |
| `ws-02` | PixelCraft | `pixelcraft` | `u-02` | `Owner` |

### `subscriptions` (referencing `plans`: `pl-free`, `pl-pro`)
| id | workspace_id | plan_code | status | max_spaces | max_testimonials_per_space |
|---|---|---|---|---|---|
| `sub-01` | `ws-01` | `FREE` | `Free` | `3` | `100` |
| `sub-02` | `ws-02` | `PRO` | `Active` | `25` | `1000` |

### `spaces`
| id | workspace_id | name | public_slug | status | rating_enabled | theme_preset |
|---|---|---|---|---|---|---|
| `sp-01` | `ws-01` | Client Love | `client-love-8f2a1` | `Active` | `true` (1–5) | `clean-light` |
| `sp-02` | `ws-01` | Beta Launch | `beta-launch-3c91e` | `Paused` | `false` | `midnight` |
| `sp-03` | `ws-02` | Web Design Reviews | `web-design-4b77d` | `Active` | `true` (1–5) | `warm-paper` |
| `sp-04` | `ws-02` | SaaS Retainers | `saas-retainers-9e10c` | `Active` | `true` (1–10) | `minimal` |

### `space_form_fields` (sample subset)
| id | space_id | field_key | label | field_type | is_built_in | is_enabled | is_required | sort_order |
|---|---|---|---|---|---|---|---|---|
| `sff-01` | `sp-01` | `company_name` | Company | `built_in_text` | `true` | `true` | `false` | `1` |
| `sff-02` | `sp-01` | `profile_photo` | Profile Photo | `built_in_photo` | `true` | `true` | `false` | `2` |
| `sff-03` | `sp-01` | `q_fav_feature` | Favorite feature? | `short_text` | `false` | `true` | `false` | `3` |
| `sff-04` | `sp-03` | `q_live_url` | Live site URL | `url` | `false` | `true` | `true` | `1` |

### `files`
| id | workspace_id | object_key | content_type | size_bytes |
|---|---|---|---|---|
| `fl-01` | `ws-01` | `workspaces/ws-01/uploads/fl-01.webp` | `image/webp` | `48210` |
| `fl-02` | `ws-02` | `workspaces/ws-02/uploads/fl-02.jpg` | `image/jpeg` | `91400` |

### `testimonials`
| id | space_id | contributor_name | profile_image_file_id | rating | public_display_consent | status | is_favorite | is_wall_of_love | deleted_at_utc |
|---|---|---|---|---|---|---|---|---|---|
| `tm-01` | `sp-01` | Nadia Karim | `fl-01` | `5` | `true` | `Published` | `true` | `true` | `null` |
| `tm-02` | `sp-01` | Tariq Hasan | `null` | `4` | `true` | `Pending` | `false` | `false` | `null` |
| `tm-03` | `sp-01` | Sara Ali | `null` | `5` | `false` | `Pending` | `false` | `false` | `null` |
| `tm-11` | `sp-01` | Spam Bot | `null` | `1` | `false` | `Pending` | `false` | `false` | `2026-12-06T11:00:00Z` |
| `tm-04` | `sp-02` | John Smith | `null` | `5` | `true` | `Published` | `false` | `false` | `null` |
| `tm-05` | `sp-02` | Maya Lin | `null` | `3` | `true` | `Hidden` | `false` | `false` | `null` |
| `tm-06` | `sp-03` | Elena Vance | `fl-02` | `5` | `true` | `Published` | `true` | `true` | `null` |
| `tm-07` | `sp-03` | David Park | `null` | `4` | `true` | `Published` | `false` | `true` | `null` |
| `tm-08` | `sp-03` | Omar Faruk | `null` | `5` | `true` | `Pending` | `false` | `false` | `null` |
| `tm-09` | `sp-04` | Priya Nair | `null` | `9` | `true` | `Published` | `true` | `false` | `null` |
| `tm-10` | `sp-04` | Lucas Meyer | `null` | `null` | `false` | `Hidden` | `false` | `false` | `null` |

### `testimonial_custom_answers`
| id | testimonial_id | field_id | field_key_snapshot | question_label_snapshot | answer_text |
|---|---|---|---|---|---|
| `tca-01` | `tm-01` | `sff-03` | `q_fav_feature` | Favorite feature? | One-click widget embed |
| `tca-02` | `tm-06` | `sff-04` | `q_live_url` | Live site URL | `https://vance.design` |

### `widgets`, `widget_spaces`, & `widget_testimonials`
| widget_id | workspace_id | name | public_key | selection_mode | layout | linked_spaces | curated_testimonials |
|---|---|---|---|---|---|---|---|
| `wd-01` | `ws-01` | Homepage Carousel | `wk_9fA2xL8qP1` | `ALL_ELIGIBLE` | `carousel` | `sp-01`, `sp-02` | *(dynamic)* |
| `wd-02` | `ws-02` | Agency Wall of Love | `wk_4mT7vR2nZ8` | `WALL_OF_LOVE` | `masonry` | `sp-03`, `sp-04` | *(dynamic)* |
| `wd-03` | `ws-02` | Featured Retainers | `wk_7kC1pW5dX3` | `CURATED` | `grid` | *(optional)* | `tm-06` (1), `tm-09` (2) |

*(Resulting public widget payloads: `wd-01` returns `tm-01` & `tm-04`; `wd-02` returns `tm-06` & `tm-07`; `wd-03` returns `tm-06` & `tm-09`—always excluding `contributor_email`, `Pending`, `Hidden`, soft-deleted, and non-consented rows.)*

---

## 6. Modular Monolith App Mapping (`TestimonialSite.Api`)

| Django App | Models Owned |
|---|---|
| `accounts` | `User` |
| `workspaces` | `Workspace`, `WorkspaceMember` |
| `spaces` | `Space`, `SpaceFormField` |
| `testimonials` | `Testimonial`, `TestimonialCustomAnswer` |
| `widgets` | `Widget`, `WidgetSpace`, `WidgetTestimonial` |
| `billing` | `Plan`, `Subscription`, `StripeWebhookEvent` |
| `core` / `audit` | `File`, `AuditLog` |
