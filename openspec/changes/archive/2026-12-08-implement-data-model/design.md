# Design

## Context

`TestimonialSite.Api` is a Django 6.0.11 + DRF project configured to support SQLite, MySQL 8.0, and PostgreSQL (`DB_ENGINE`), Celery + Redis (with eager mode fallback), and S3/local storage. Currently only the `accounts` app exists with an empty `AbstractUser` subclass (`accounts/models.py`), a `BigAutoField`/`username` `0001_initial.py` migration, a local development `db.sqlite3`, and placeholder auth views/tests. No domain apps or tables from `docs/data-model.md` exist yet.

See [proposal.md](file:///C:/00_WorkingDir/LnD/TestimonialSite/openspec/changes/implement-data-model/proposal.md) for motivation and scope.

## Goals / Non-Goals

**Goals:**
- Implement all 19 tables, columns, nullability, defaults, `CheckConstraint`s, `UniqueConstraint`s, indexes, and referential actions (`PROTECT`/`CASCADE`/`SET NULL`) from `docs/data-model.md` portably across SQLite, MySQL 8.0, and PostgreSQL.
- Establish `accounts.User` (UUIDv7, email-only, soft-delete-aware) as `AUTH_USER_MODEL` from a clean initial migration before any dependent migrations.
- Centralize UUIDv7 generation, soft-delete managers (`objects` vs `all_objects`), database row-locking helpers, and domain service invariants (signup provisioning, space field seeding, plan-limit locking, material-edit revisioning, widget eligibility queryset, outbox dispatch, daily stats recompute, and retention purge/scrub).

**Non-Goals:**
- Full REST API endpoints/UI pages for workspaces, spaces, testimonials, widgets, or Stripe checkout beyond the existing `accounts` auth surface and data-layer services/querysets/tasks needed to satisfy `docs/data-model.md` §13.
- Phase 2 capabilities (team invite flows, multi-workspace creation UI, video testimonials, widget impression analytics, AI rewrites, full-text search tables).

## Decisions

### 1. Shared `core` module for UUIDv7, soft delete, and locking primitives
- **Decision:** Create a non-app `core/` package (`core/uuids.py`, `core/models.py`, `core/db.py`, `core/validators.py`) providing `new_uuid()` (wrapping `uuid6.uuid7()`), `TimestampedModel`, `AppendOnlyModel`, `SoftDeleteQuerySet`, `SoftDeleteManager`, and `lock_subscription_for_workspace()`.
- **Rationale:** Keeps UUIDv7 generation to a single call site (`docs/data-model.md` §3.1), avoids duplicating soft-delete filtering across 6 entities, and isolates SQLite `BEGIN IMMEDIATE` vs MySQL/PostgreSQL `select_for_update()` differences in one helper.
- **Alternative considered:** Putting base classes inside `accounts` or duplicating managers per app. Rejected because it creates cross-app dependency cycles and drift in soft-delete behavior.

### 2. Clean replacement of `accounts.User` and initial migration
- **Decision:** Replace `accounts.User(AbstractUser)` with `AbstractBaseUser` + `PermissionsMixin` matching `docs/data-model.md` §5.1, remove `username`/`first_name`/`last_name`, set `USERNAME_FIELD = 'email_normalized'`, update `accounts` serializers/views/admin/templates/tests for email-only login/registration, remove the local dev `db.sqlite3`, and regenerate `accounts/migrations/0001_initial.py` before migrating the new apps.
- **Rationale:** Altering `BigAutoField` to `UUIDField` on `AUTH_USER_MODEL` via incremental migrations fails or leaves inconsistent FK column types in SQLite/MySQL (`auth`, `admin`, `sessions`). Since no production data exists, a clean initial migration matches `docs/data-model.md` §10.
- **Alternative considered:** Keeping `AbstractUser` and adding `AlterField` migrations. Rejected per `docs/data-model.md` §10 guidance and cross-engine FK migration fragility.

### 3. Explicit `db_table` names and Django 6.0 `CompositePrimaryKey`
- **Decision:** Explicitly set `Meta.db_table` on all 19 models to the exact singular `snake_case` names in `docs/data-model.md` (e.g., `user`, `workspace_membership`, `space_daily_stat`). Use Django 6.0 `models.CompositePrimaryKey` on `WidgetSpace`, `WidgetTestimonial`, and `SpaceDailyStat`.
- **Rationale:** Django's default `<app>_<model>` naming would prefix tables (`workspaces_workspace`, etc.) instead of the approved schema. Django 6.0.11 natively supports `CompositePrimaryKey`, matching the spec's composite PK exception without surrogate `id` columns.
- **Alternative considered:** Surrogate UUID PKs on join tables with unique constraints. Rejected to adhere strictly to `docs/data-model.md` §3.1 and §5.14–5.15, §5.19.

### 4. Portable constraints and application-boundary enforcement
- **Decision:** Express all status/enum checks, `slug_frozen_at`, consent/hash rules, and positive-number checks using Django `models.CheckConstraint` (`condition=...` in Django 6.0) and `UniqueConstraint` (no partial unique indexes, since MySQL 8.0 lacks them). Enforce single-`OWNER` per workspace, reserved slug blocking, `email_normalized` / `slug` lowercasing, JSON schema validation (`theme_config`, `options`, `config`, `snapshot`), and `WidgetSpace`/`WidgetTestimonial` `source_mode` consistency in dedicated service/serializer modules.
- **Rationale:** Ensures identical DDL and constraint behavior across SQLite, MySQL 8.0, and PostgreSQL while enforcing rules that cannot be expressed portably in MySQL 8.0.
- **Alternative considered:** PostgreSQL-only partial unique indexes (`condition=Q(role='OWNER')`). Rejected because `requirements.txt` and `settings.py` explicitly support MySQL 8.0.

### 5. Service layer for domain invariants and atomic transactions
- **Decision:** Implement explicit domain service modules (`accounts/services.py`, `spaces/services.py`, `testimonials/services.py`, `widgets/selectors.py` or `services.py`, `billing/services.py`, `operations/services.py`) rather than implicit Django `post_save` signals for signup provisioning, system-field seeding, material-edit revisioning, and outbox enqueuing.
- **Rationale:** Explicit `transaction.atomic()` service functions make concurrency locking (`lock_subscription_for_workspace`), audit logging, and transactional `EmailOutbox` writes predictable, testable, and free of hidden signal ordering bugs.
- **Alternative considered:** Django model signals (`post_save`). Rejected for cross-aggregate operations because signals obscure transaction boundaries and complicate unit testing.

### 6. Reusable widget eligibility queryset and PII projection
- **Decision:** Implement a single canonical queryset helper (e.g., `widgets.selectors.eligible_testimonials_for_widget(widget)`) encapsulating the exact §6.1 predicate (`status='PUBLISHED'`, `public_display_consent=True`, `consent_renewal_required=False`, `deleted_at__isnull=True`, `space__deleted_at__isnull=True`, `space__status__in=['ACTIVE', 'PAUSED']`, and `SPACES` vs `CURATED` source filtering plus `select_related('avatar_file')`) and a dedicated public serializer projecting only safe display fields.
- **Rationale:** Prevents eligibility drift or accidental PII leaks (`contributor_email`, hashes, consent timestamps) across future widget endpoints.

### 7. Configurable outbox dispatcher and idempotent retention tasks
- **Decision:** Implement `operations` services + Celery tasks (`config/celery.py` + `operations/tasks.py`) + Django management commands for:
  - Plan seeding (`seed_plans` / migration or idempotent command creating `FREE` 3/100 and `PRO` 25/1000).
  - Email outbox dispatch (`EMAIL_DISPATCH_INTERVAL_SECONDS`, default `60`, atomic claim with `select_for_update(skip_locked=True)` on PostgreSQL/MySQL and atomic update fallback on SQLite, backoff `1m/5m/15m/1h/6h`, stale-lock reclaim after `EMAIL_LOCK_TIMEOUT_SECONDS` default `600`).
  - `SpaceDailyStat` recomputation (`ANALYTICS_REFRESH_MINUTES` default `10`) via idempotent upsert/update-or-create.
  - Retention tasks: 30-day soft-delete child-to-parent purge, 90-day abuse scrub, 180-day webhook payload `{}` purge, 30-day email outbox redaction, 12-month audit purge, and 7-day orphan `FileAsset` cleanup.
- **Rationale:** Separates scheduling configuration from data schema and guarantees safe concurrent/repeated execution.

## Risks / Trade-offs

- **[Resetting `accounts/migrations/0001_initial.py`]** → Local `db.sqlite3` must be recreated before running `migrate`; mitigated by documenting the reset in the migration plan and having zero production data.
- **[SQLite vs MySQL/PostgreSQL locking differences]** → SQLite does not support `SELECT ... FOR UPDATE` row locks (`select_for_update()` is a no-op on SQLite) and raises `OperationalError` on concurrent writes unless transactions use `BEGIN IMMEDIATE`. → Mitigate by executing `BEGIN IMMEDIATE` on SQLite inside `lock_subscription_for_workspace()` and testing concurrency behavior on the active backend plus verifying query/constraint compatibility.
- **[Django 6.0 `CompositePrimaryKey` edge cases with admin/migrations/ORM]** → Newer feature in Django 5.2/6.0; some third-party admin/DRF helpers assume single-column `pk`. → Mitigate by using explicit `widget_id`/`space_id`/`stat_date` queries for composite-PK models, avoiding `ModelAdmin` assumptions on composite PKs where unsupported, and covering all three composite-PK models with CRUD + migration tests.
- **[`CheckConstraint` syntax in Django 6.0]** → Django 6.0 uses `CheckConstraint(condition=..., name=...)` (deprecated `check=` removed in 6.0). → Mitigate by running `makemigrations`, `migrate`, `manage.py check`, and `ruff` checks to verify zero deprecation or migration issues.

## Migration Plan

1. Add `uuid6` to `TestimonialSite.Api/requirements.txt` (and install in `.venv` / update lockfile).
2. Remove local `TestimonialSite.Api/db.sqlite3` and the placeholder `accounts/migrations/0001_initial.py`.
3. Implement `core/` and all 8 app models (`accounts`, `workspaces`, `billing`, `spaces`, `testimonials`, `widgets`, `files`, `operations`) and register all apps in `config/settings.py`.
4. Run `python manage.py makemigrations` so `accounts/migrations/0001_initial.py` is generated first with UUIDv7 `User`, followed by initial migrations for the 7 new apps.
5. Run `python manage.py migrate` on a fresh database, seed `FREE` and `PRO` plans via idempotent data migration or seed command, and run the full `pytest` and `ruff` suite.
