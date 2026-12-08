# spaces-and-forms Specification

## Purpose

Defines testimonial collection spaces, lifecycle transitions with public slug freezing, versioned theme presentation, and per-space system and custom form fields.

## Requirements

### Requirement: Space lifecycle and public slug freezing
The system SHALL manage spaces through `DRAFT`, `ACTIVE`, `PAUSED`, and `ARCHIVED` statuses with globally unique lowercase `public_slug`, freezing `slug_frozen_at` upon first activation and blocking edits after freeze.

#### Scenario: First activation freezes public_slug
- **WHEN** a `DRAFT` space transitions to `ACTIVE` for the first time
- **THEN** `slug_frozen_at` is recorded and subsequent attempts to change `public_slug` are rejected

#### Scenario: Active or paused space requires frozen slug at database level
- **WHEN** a row attempts to enter `ACTIVE` or `PAUSED` with `slug_frozen_at` null
- **THEN** the database check constraint rejects the write

#### Scenario: Never-activated draft can be archived without freezing slug
- **WHEN** a `DRAFT` space with `slug_frozen_at = null` is transitioned to `ARCHIVED`
- **THEN** the update succeeds and the space remains inaccessible publicly

### Requirement: Space lifecycle submission and widget eligibility
The system SHALL accept new submissions only when a space is `ACTIVE` and non-deleted, while allowing `PAUSED` spaces to remain eligible for widgets without accepting new submissions.

#### Scenario: Paused space blocks new submissions but keeps widgets working
- **WHEN** a space is in `PAUSED` status
- **THEN** public submission requests are rejected while previously published testimonials remain eligible for widget delivery

#### Scenario: Archived or soft-deleted space is hidden from public pages and widgets
- **WHEN** a space is `ARCHIVED` or has `deleted_at` set
- **THEN** its public page behaves as `404` and its testimonials are excluded from widget delivery

### Requirement: Space presentation configuration
The system SHALL store space copy columns (`title`, `subtitle`, `description`, `confirmation_message`), optional `logo_file` reference (`ON DELETE SET NULL`), `theme_config` JSON, and `theme_schema_version`.

#### Scenario: Deleting logo file asset preserves space
- **WHEN** a `FileAsset` referenced by `space.logo_file` is purged
- **THEN** `space.logo_file` is set to null and the space record remains intact

### Requirement: System form fields seeded per space
The system SHALL automatically seed the nine built-in `SpaceFormField` rows upon space creation: `full_name`, `email`, and `content` as required and enabled, and `company`, `job_title`, `website`, `social_url`, `photo`, and `rating` (default scale `{"min":1,"max":5}`) as optional and disabled.

#### Scenario: New space initializes nine system fields
- **WHEN** a new space is created
- **THEN** all nine system `SpaceFormField` rows exist for that space with unique `(space, field_key)` and `(space, system_key)`

#### Scenario: Core required system fields cannot be disabled
- **WHEN** an owner attempts to disable `full_name`, `email`, or `content`
- **THEN** the service rejects the modification

### Requirement: Custom form fields and answer preservation
The system SHALL support custom `SpaceFormField` rows (`system_key = null`) across types `TEXT`, `LONG_TEXT`, `EMAIL`, `URL`, `PHOTO`, `RATING`, and `CHOICE` with validated `options` JSON, blocking deletion when answers reference the field.

#### Scenario: Disabling a custom field preserves historical answers
- **WHEN** an owner sets `is_enabled = false` on a custom field that has existing answers
- **THEN** historical `TestimonialAnswer` rows remain intact and new submissions omit the field

#### Scenario: Deleting an answered field is blocked
- **WHEN** an operation attempts to delete a `SpaceFormField` referenced by one or more `TestimonialAnswer` rows
- **THEN** the `PROTECT` foreign-key constraint rejects the deletion
