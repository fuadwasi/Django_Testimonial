# operations-and-retention Specification

## Purpose

Defines append-only PII-free audit logging, transactional email outbox delivery, idempotent daily space statistics, and scheduled purge and data-retention jobs.

## Requirements

### Requirement: Append-only PII-free audit log
The system SHALL record domain events in `AuditLog` (`workspace` `SET NULL`, `actor_user_id` without FK, `actor_type` in `USER`/`SYSTEM`/`STRIPE`, namespaced `action`, `entity_type`, `entity_id`, `metadata`, `occurred_at`) with no `updated_at` and no PII in `metadata`.

#### Scenario: Audit log survives workspace or user purge
- **WHEN** a workspace or user is purged
- **THEN** existing `AuditLog` rows remain preserved (`workspace` set to null, `actor_user_id` retained) alongside a final purge audit entry

### Requirement: Transactional email outbox and configurable dispatcher
The system SHALL enqueue `EmailOutbox` rows in the same database transaction as the triggering business write, support optional unique `dedupe_key`, and dispatch due rows at a configurable interval (default 60 seconds) using atomic claiming, backoff retries (`1m`, `5m`, `15m`, `1h`, `6h`), and stale-lock reclamation.

#### Scenario: Rolled-back transaction does not send email
- **WHEN** a business transaction enqueues an `EmailOutbox` row and then fails and rolls back
- **THEN** no `EmailOutbox` row is persisted or dispatched

#### Scenario: Stale processing row is reclaimed after lock timeout
- **WHEN** a worker claims a row (`status = PROCESSING`, `locked_at` set) and crashes past the lock timeout
- **THEN** a subsequent dispatcher run reclaims the stale row and retries delivery up to `max_attempts`

#### Scenario: Duplicate dedupe_key prevents duplicate enqueue
- **WHEN** a write attempts to enqueue a second `EmailOutbox` row with an existing non-null `dedupe_key`
- **THEN** the uniqueness constraint rejects the duplicate

### Requirement: Idempotent daily space analytics
The system SHALL store UTC daily metrics in `SpaceDailyStat` keyed by composite `(space, stat_date)` (`submissions`, `rating_sum`, `rating_count`, `distinct_contributors`, `computed_at`) and recompute today and yesterday idempotently.

#### Scenario: Recompute handles late submissions and soft deletes idempotently
- **WHEN** a testimonial is soft-deleted or added with a backdated `submitted_at` and `SpaceDailyStat` is recomputed
- **THEN** `submissions`, `rating_sum`, `rating_count`, and `distinct_contributors` converge to the exact non-deleted counts without duplicating rows

### Requirement: Scheduled data retention and purge lifecycle
The system SHALL provide idempotent retention jobs for 30-day soft-delete child-to-parent purge (retaining `FileAsset` row if storage object deletion fails), 90-day abuse metadata scrub, 180-day webhook payload purge (`{}`), 30-day email outbox redaction/deletion, 12-month audit purge, and 7-day orphan file cleanup.

#### Scenario: Soft-delete purge respects 30-day grace period and child-first order
- **WHEN** the purge job runs on soft-deleted entities older than 30 days
- **THEN** child records and storage objects are removed before parent records, entities within 30 days remain untouched, and a system audit entry is recorded per purge

#### Scenario: Failed storage deletion defers file_asset row removal
- **WHEN** deleting the object from storage fails during `FileAsset` purge
- **THEN** the `FileAsset` row is retained so the next purge run retries deletion

#### Scenario: Abuse scrub nulls IP hash and user agent after 90 days
- **WHEN** `abuse_data_expires_at <= now`
- **THEN** the scrub job sets `submitted_ip_hash = null` and `submitted_user_agent = null` idempotently
