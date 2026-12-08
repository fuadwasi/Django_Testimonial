# widgets-and-delivery Specification

## Purpose

Defines embeddable widgets, space-based and curated testimonial selection modes, rotatable public keys, versioned appearance configs, and the public widget eligibility contract.

## Requirements

### Requirement: Widget configuration and key rotation
The system SHALL store widgets with a globally unique `public_key`, `source_mode` (`SPACES` or `CURATED`), versioned `config` JSON (`config_schema_version`), `is_active` toggle, `last_rotated_at`, and soft-delete `deleted_at`.

#### Scenario: Rotating widget public_key invalidates the old key immediately
- **WHEN** a workspace member rotates a widget's `public_key`
- **THEN** `public_key` is replaced, `last_rotated_at` is updated, an audit event is recorded, and lookups using the previous key stop resolving

#### Scenario: Inactive or soft-deleted widget is not served publicly
- **WHEN** a public request targets a widget with `is_active = false` or `deleted_at` set
- **THEN** the widget returns no public payload

### Requirement: Space and curated source selections
The system SHALL associate `SPACES` widgets with spaces via composite-key `WidgetSpace` and `CURATED` widgets with ordered testimonials via composite-key `WidgetTestimonial`, rejecting mismatched source-mode associations at the service boundary.

#### Scenario: Curated widget rejects WidgetSpace association
- **WHEN** an operation attempts to attach a `WidgetSpace` row to a widget with `source_mode = CURATED`
- **THEN** the service rejects the operation

#### Scenario: Curated ordering handles position ties deterministically
- **WHEN** two `WidgetTestimonial` rows share the same `position`
- **THEN** query results order deterministically by `(position, testimonial_id)`

### Requirement: Single reusable public widget eligibility predicate
The system SHALL filter public widget testimonials through one shared eligibility queryset requiring `testimonial.status = PUBLISHED`, `public_display_consent = true`, `consent_renewal_required = false`, `testimonial.deleted_at IS NULL`, `space.deleted_at IS NULL`, and `space.status IN ('ACTIVE', 'PAUSED')`.

#### Scenario: Re-consent or hidden testimonial is excluded even if curated
- **WHEN** a testimonial included in `WidgetTestimonial` is `HIDDEN`, soft-deleted, lacks public consent, has `consent_renewal_required = true`, or belongs to an `ARCHIVED` or soft-deleted space
- **THEN** the eligibility queryset omits that testimonial while returning all other eligible curated items

#### Scenario: Public widget payload omits private fields
- **WHEN** a public widget payload is serialized
- **THEN** it includes only public display fields (`id`, `content`, `rating`, `contributor_name`, `company_name`, `job_title`, ready avatar URL if `showAvatar` is enabled, `submitted_at` date) and never `contributor_email`, consent timestamps, IP hashes, space IDs, or moderation flags
