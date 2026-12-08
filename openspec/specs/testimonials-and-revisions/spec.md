# testimonials-and-revisions Specification

## Purpose

Defines submitted testimonials, normalized contributor emails, custom field answers, consent and policy hashing, append-only revision history, material-edit consent renewal, and abuse metadata expiration.

## Requirements

### Requirement: Testimonial submission and contributor snapshot
The system SHALL store testimonials with typed built-in columns, plain-text `content` (never raw HTML), lowercased `contributor_email_normalized` (indexed, non-unique across workspaces/spaces), optional `avatar_file` (`ON DELETE SET NULL`), and `rating` validated against the space's rating field scale.

#### Scenario: Same contributor submits across multiple workspaces
- **WHEN** `nadia@example.com` submits testimonials to spaces in two different workspaces
- **THEN** both testimonial rows are persisted independently without a global uniqueness collision

#### Scenario: Rating outside configured scale is rejected
- **WHEN** a testimonial submission provides `rating = 6` for a space whose rating field `options` specify `{"min":1,"max":5}`
- **THEN** the submission is rejected at validation

### Requirement: Consent capture and publication guardrails
The system SHALL enforce database constraints ensuring a testimonial cannot be `PUBLISHED` without `public_display_consent = true`, and requiring `public_display_consent_at`, `consented_content_hash`, and `social_sharing_consent_at` whenever the corresponding consent boolean is true.

#### Scenario: Publishing without public display consent fails
- **WHEN** an operation attempts to set `status = PUBLISHED` while `public_display_consent = false`
- **THEN** the database check constraint rejects the transition

#### Scenario: Public display consent records timestamp, policy version, and hash
- **WHEN** a contributor submits a testimonial with public display consent enabled
- **THEN** `public_display_consent_at`, `consent_policy_version`, and SHA-256 `consented_content_hash` are persisted atomically

### Requirement: Custom field answers
The system SHALL store custom form field answers (`system_key IS NULL`) in `TestimonialAnswer` with unique `(testimonial, field)` and validate `CHOICE` values against the field's defined `options` keys.

#### Scenario: Invalid CHOICE key is rejected
- **WHEN** a submission provides a `CHOICE` answer whose key is not defined in `field.options.choices`
- **THEN** the submission fails validation

### Requirement: Append-only revisions and material-edit consent renewal
The system SHALL record an initial `SUBMISSION` row and subsequent `CONTENT`, `ATTRIBUTION`, `MODERATION`, and `CONSENT` rows in append-only `TestimonialRevision` with strictly increasing `(testimonial, revision_number)` and `edited_by_user_id` without a user FK.

#### Scenario: Material edit triggers consent renewal and unpublishes testimonial
- **WHEN** a workspace member performs a material `CONTENT` or `ATTRIBUTION` edit on a `PUBLISHED` testimonial
- **THEN** a revision with `is_material = true` is appended, `consent_renewal_required` is set to `true`, and `status` transitions to `PENDING`

#### Scenario: Non-material typo fix keeps consent valid
- **WHEN** a non-material `CONTENT` edit is recorded with `is_material = false`
- **THEN** the revision is appended without setting `consent_renewal_required = true`

#### Scenario: Revision author ID survives user purge
- **WHEN** a user who edited a testimonial is purged
- **THEN** `testimonial_revision.edited_by_user_id` retains the UUID value without breaking referential integrity

### Requirement: Moderation, curation flags, and abuse metadata expiration
The system SHALL support `PENDING`, `PUBLISHED`, and `HIDDEN` statuses alongside independent `is_favorite` and `is_wall_of_love` flags, and capture `submitted_ip_hash` (HMAC-SHA256), truncated `submitted_user_agent`, and `abuse_data_expires_at = submitted_at + 90 days`.

#### Scenario: Abuse metadata expiration is initialized at submission
- **WHEN** a testimonial is submitted at `submitted_at`
- **THEN** `abuse_data_expires_at` is set to `submitted_at + 90 days` and no raw IP address is stored
