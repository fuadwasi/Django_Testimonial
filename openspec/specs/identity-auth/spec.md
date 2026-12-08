# identity-auth Specification

## Purpose

Provides email-based user identity, normalized email uniqueness, verification and localization metadata, soft deletion, and atomic workspace/subscription provisioning on signup.

## Requirements

### Requirement: Email-only user identity without usernames
The system SHALL represent each user with an unguessable time-ordered UUID identifier, a trimmed display email, a lowercased normalized email, a password hash, and no username field.

#### Scenario: User created with mixed-case email
- **WHEN** a user account is created with email `  Amina@Acme.Test  `
- **THEN** the display email is stored trimmed as `Amina@Acme.Test` and `email_normalized` is stored as `amina@acme.test`

#### Scenario: Duplicate email rejected regardless of case
- **WHEN** a registration attempts to use `AMINA@acme.test` while `amina@acme.test` already exists (including soft-deleted users)
- **THEN** the registration is rejected due to duplicate normalized email

### Requirement: Email verification and display preferences
The system SHALL track email verification timestamps, account activation status, and per-user `timezone` (default `UTC`) and `locale` (default `en`), resetting verification when the email changes.

#### Scenario: Email address change clears verification
- **WHEN** a verified user updates their email address
- **THEN** `email_verified_at` is reset to null until the new address is verified

#### Scenario: Default localization preferences on signup
- **WHEN** a user registers without specifying timezone or locale
- **THEN** the account defaults to `timezone = UTC` and `locale = en`

### Requirement: Email-based authentication
The system SHALL authenticate users by normalized email and password and deny login to inactive or soft-deleted users.

#### Scenario: Login succeeds regardless of email casing
- **WHEN** an active user with `amina@acme.test` signs in using `Amina@Acme.Test` and the valid password
- **THEN** authentication succeeds and establishes a user session

#### Scenario: Soft-deleted user cannot sign in
- **WHEN** a soft-deleted user (`deleted_at` set and `is_active = false`) attempts to sign in
- **THEN** authentication is rejected

### Requirement: Atomic signup provisioning
The system SHALL atomically create the user, a personal workspace, an `OWNER` membership, and an active `FREE` subscription in a single transaction on registration.

#### Scenario: New user signup provisions tenant and billing baseline
- **WHEN** a new user registers successfully
- **THEN** the user, a personal workspace, an `OWNER` membership linking them, and a `FREE` subscription with `status = ACTIVE` all exist atomically

#### Scenario: Failure during provisioning rolls back user creation
- **WHEN** workspace or subscription creation fails during registration
- **THEN** the transaction rolls back and no orphan user record is persisted

### Requirement: Account soft delete and ownership guardrail
The system SHALL mark deleted user accounts with `deleted_at` and `is_active = false` and block deletion when the user is the sole `OWNER` of an active workspace.

#### Scenario: Sole owner blocked from deleting account without workspace resolution
- **WHEN** a user who is the sole `OWNER` of an active workspace requests account deletion without deleting the workspace
- **THEN** the system rejects the request with an actionable error instead of orphaning the workspace
