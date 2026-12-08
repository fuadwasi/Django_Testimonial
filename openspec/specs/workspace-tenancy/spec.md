# workspace-tenancy Specification

## Purpose

Defines the multi-tenant workspace boundary, membership roles, globally unique workspace slugs, soft deletion, and non-revealing cross-tenant isolation.

## Requirements

### Requirement: Workspace entity and slug uniqueness
The system SHALL store workspaces with a UUID identifier, display name, globally unique lowercase URL-safe `slug`, `is_active` switch, and soft-delete timestamp (`deleted_at`).

#### Scenario: Reserved workspace slug is rejected
- **WHEN** a user attempts to create or rename a workspace with a reserved slug (`api`, `admin`, `app`, `s`, `widgets`, `static`, `media`, `public`, or `health`)
- **THEN** the operation is rejected at the service boundary

#### Scenario: Soft-deleted workspace retains its slug until purge
- **WHEN** a workspace is soft-deleted and another workspace requests the same `slug`
- **THEN** the uniqueness constraint rejects the reuse until the soft-deleted workspace is purged

### Requirement: Workspace membership and single-owner invariant
The system SHALL link users to workspaces via unique `(workspace, user)` memberships supporting roles `OWNER`, `ADMIN`, `EDITOR`, `BILLING`, and `VIEWER`, enforcing exactly one `OWNER` per workspace.

#### Scenario: Duplicate membership for the same user and workspace is rejected
- **WHEN** an operation attempts to add a second membership row for a user who is already a member of that workspace
- **THEN** the database uniqueness constraint rejects the duplicate row

#### Scenario: Workspace creation assigns exactly one OWNER
- **WHEN** a workspace is created through the workspace service
- **THEN** exactly one `OWNER` membership row is created for the creator

### Requirement: Soft delete visibility and cross-tenant isolation
The system SHALL exclude soft-deleted workspaces and tenant-owned entities from default queries and return a non-revealing `404` when an authenticated user accesses another tenant's resource or a soft-deleted detail route.

#### Scenario: Cross-tenant detail access returns non-revealing 404
- **WHEN** a user belonging to Workspace A requests a space, testimonial, widget, or file asset owned by Workspace B
- **THEN** the response is `404` without revealing whether the target ID exists

#### Scenario: Soft-deleted entity behaves as 404 on detail lookup
- **WHEN** an owner requests a detail route for a soft-deleted space, testimonial, widget, or file asset
- **THEN** the default query excludes the row and the endpoint returns `404`
