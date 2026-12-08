# billing-subscriptions Specification

## Purpose

Defines subscription plans, minor-unit pricing, per-workspace subscription records, concurrency-safe quota enforcement, and idempotent Stripe webhook event logging.

## Requirements

### Requirement: Plans and minor-unit pricing catalog
The system SHALL store `Plan` records (`code`, `name`, `max_spaces > 0`, `max_testimonials_per_space > 0`, `is_active`) and `PlanPrice` records (`plan`, uppercase ISO-4217 `currency`, `interval` in `MONTH`/`YEAR`, `amount_minor >= 0`, nullable unique `stripe_price_id`).

#### Scenario: Seeded FREE and PRO plans exist
- **WHEN** the initial plan catalog is seeded
- **THEN** `FREE` (`max_spaces = 3`, `max_testimonials_per_space = 100`) and `PRO` (`max_spaces = 25`, `max_testimonials_per_space = 1000`) plans exist and are active

#### Scenario: Negative minor amount or zero limit is rejected
- **WHEN** a plan limit `<= 0` or a plan price `amount_minor < 0` is persisted
- **THEN** the database check constraint rejects the write

### Requirement: One subscription per workspace
The system SHALL assign exactly one `Subscription` row to every workspace (defaulting to `FREE` with `status = ACTIVE` and null provider fields) and protect `workspace`, `plan`, and `plan_price` references from accidental deletion.

#### Scenario: Free workspace has an explicit subscription row
- **WHEN** a workspace is created on the free tier
- **THEN** it has a `Subscription` row referencing the `FREE` plan with `status = ACTIVE`, `plan_price = null`, and null Stripe identifiers

#### Scenario: Deleting a referenced plan is blocked
- **WHEN** an operation attempts to delete a `Plan` or `PlanPrice` referenced by an existing `Subscription`
- **THEN** the `PROTECT` referential action blocks the deletion

### Requirement: Concurrency-safe plan limit enforcement
The system SHALL enforce `max_spaces` and `max_testimonials_per_space` inside an atomic transaction that locks the workspace subscription row (`SELECT ... FOR UPDATE` or SQLite `BEGIN IMMEDIATE`), counting non-deleted rows only.

#### Scenario: Concurrent space creation cannot exceed max_spaces
- **WHEN** a workspace at `max_spaces - 1` active spaces receives two concurrent space-creation requests
- **THEN** only one request succeeds and the second is rejected for exceeding the plan limit

#### Scenario: Soft-deleted entities do not count toward quota
- **WHEN** a space or testimonial is soft-deleted
- **THEN** quota is released immediately, and restoring it later fails if the current count already meets or exceeds the plan limit

#### Scenario: Plan downgrade preserves existing data
- **WHEN** a workspace downgrades to a plan with lower limits than its current active usage
- **THEN** existing spaces and testimonials remain readable, while creating or restoring beyond the new limit is blocked

### Requirement: Idempotent Stripe webhook event log
The system SHALL persist incoming Stripe webhook events in `StripeWebhookEvent` keyed by unique `provider_event_id` without a workspace foreign key, tracking `status` (`RECEIVED`, `PROCESSING`, `PROCESSED`, `FAILED`, `IGNORED`), `attempts`, `last_error`, and raw `payload`.

#### Scenario: Duplicate Stripe event is rejected at insert
- **WHEN** Stripe delivers an event with a `provider_event_id` that already exists
- **THEN** the uniqueness constraint identifies the duplicate and prevents double processing

#### Scenario: Webhook log survives workspace purge
- **WHEN** a workspace and its subscription are purged
- **THEN** associated `StripeWebhookEvent` records remain intact for the 180-day retention window
