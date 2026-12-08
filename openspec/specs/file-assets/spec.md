# file-assets Specification

## Purpose

Defines workspace-scoped uploaded media assets, upload/scan readiness states, typed foreign-key references from spaces and testimonials, and soft-delete cleanup semantics.

## Requirements

### Requirement: Workspace-scoped file asset metadata and constraints
The system SHALL store `FileAsset` records with unique `storage_key`, `purpose` (`TESTIMONIAL_AVATAR`, `SPACE_LOGO`, `WORKSPACE_LOGO`), `content_type`, `size_bytes > 0`, `checksum_sha256`, optional image dimensions, `status` (`PENDING_UPLOAD`, `QUARANTINED`, `READY`, `REJECTED`, `DELETED`), `created_by_user_id` without a user FK, and `deleted_at`.

#### Scenario: Zero-byte or invalid-status file asset is rejected
- **WHEN** an operation attempts to persist a `FileAsset` with `size_bytes <= 0` or an unsupported `status` or `purpose`
- **THEN** the database check constraint rejects the write

#### Scenario: Uploader ID survives user purge
- **WHEN** the user referenced by `created_by_user_id` is purged
- **THEN** the `FileAsset` record remains valid without breaking referential integrity

### Requirement: Readiness gate for public file serving
The system SHALL serve `FileAsset` URLs publicly only when `status = READY` and `deleted_at IS NULL`, falling back to initials or no logo for `PENDING_UPLOAD`, `QUARANTINED`, `REJECTED`, or `DELETED` assets.

#### Scenario: Quarantined avatar falls back in public widget output
- **WHEN** a published testimonial references an `avatar_file` whose `status` is `QUARANTINED`
- **THEN** the testimonial renders without the avatar URL and falls back to initials

### Requirement: Typed references without polymorphic owner columns
The system SHALL link `FileAsset` to consumers via typed foreign keys (`Space.logo_file` and `Testimonial.avatar_file` with `ON DELETE SET NULL`) rather than a generic polymorphic owner pair.

#### Scenario: Purging an avatar clears testimonial reference cleanly
- **WHEN** a `FileAsset` referenced by `Testimonial.avatar_file` is purged after storage deletion
- **THEN** `Testimonial.avatar_file` becomes null and the testimonial remains intact
