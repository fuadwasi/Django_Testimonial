# Implementation Status Report — TestimonialHub

**Report date:** 2026-12-08  
**Repository:** `C:\00_WorkingDir\LnD\TestimonialSite`  
**Branch / commit:** `dev/initialize` @ `c9ab9c9`  
**Source of requirements:** `docs/Tailored_Testimonial_SaaS_PRD_SRS_With_Django.md` (PRD/SRS v1.0)  
**Source of schema:** `docs/data-model.md` (19-table MVP data model)  
**Method:** Static inspection of the API and frontend, cross-check of the archived OpenSpec change, `manage.py check`, `makemigrations --check --dry-run`, `ruff`, and a full `pytest` run.

---

## 1. Executive Summary

The project has a **complete persistence and domain-service foundation** but **almost no product-facing surface yet**. The 19-table data model, tenancy, plan entitlements, submission/consent rules, moderation services, widget eligibility rules, audit/outbox/retention jobs, and the registration flow are implemented and tested. The HTTP API beyond authentication, the Angular dashboard, the public collection page, Stripe integration, and transactional emails are still to be built.

| Area | Estimated completion | Status | Summary |
|---|---:|---|---|
| Database schema (19 tables) | 95% | 🟢 Done | Models, constraints, indexes, migrations, and seed data are in place; no pending migrations. |
| Core/domain services | 90% | 🟢 Done | Tenancy, quotas, space lifecycle, testimonial submission/moderation, widget selection, retention. |
| Authentication (backend) | 70% | 🟡 Partial | Register/login/logout/me work; email verification and password-reset flows are missing. |
| HTTP API surface (non-auth) | 5% | 🔴 Not started | `spaces`, `testimonials`, `widgets`, `billing`, `workspaces`, `files`, `operations` views are placeholders. |
| Angular dashboard | 0% | 🔴 Not started | Default Angular CLI shell; route table is empty. |
| Public collection page | 0% | 🔴 Not started | No public space endpoint or page. |
| Widget embed runtime | 30% | 🟡 Partial | Framework-free runtime renders a basic card grid; no config, layouts, theming, or backend endpoint. |
| Billing / Stripe | 15% | 🔴 Not started | Plans, subscription model, quota locks, and webhook-event table exist; no Stripe API calls, checkout, or webhook handler. |
| Email / notifications | 20% | 🟡 Partial | Outbox, retry/backoff, and Celery dispatch exist; email rendering is a placeholder and no lifecycle events enqueue mail. |
| Operations / retention | 90% | 🟢 Done | Audit log, outbox, daily stats, purge/scrub/redaction tasks, and beat schedule implemented. |
| CI / quality | 60% | 🟡 Partial | CI exists; backend test step currently discovers **0 tests** because the suite is pytest-style. |
| Dashboard analytics | 20% | 🔴 Not started | Daily stats model/task exist; no overview/trend API or charts UI. |

**Bottom line:** the "hard part" of the data layer and business rules is done. The remaining work is primarily **API wiring, end-user UI, public delivery, and third-party integration** — roughly the entire visible product.

---

## 2. What Is Done

### 2.1 Data model and infrastructure (complete)

Implemented in `TestimonialSite.Api/core/` and the domain apps, with migrations applied and verified:

- UUIDv7 primary keys, `TimestampedModel`, `AppendOnlyModel`, soft-delete manager (`objects` vs `all_objects`).
- Email/slug normalization, plain-text/HTML rejection, and `lock_subscription_for_workspace()` helpers.
- All 19 tables:
  `user`, `workspace`, `workspace_membership`, `plan`, `plan_price`, `subscription`,
  `stripe_webhook_event`, `space`, `space_form_field`, `testimonial`,
  `testimonial_answer`, `testimonial_revision`, `widget`, `widget_space`,
  `widget_testimonial`, `file_asset`, `audit_log`, `email_outbox`, `space_daily_stat`.
- Constraints for consent/status, soft-delete slug retention, single owner, reserved slugs, composite primary keys, and referential actions.
- `FREE` (3 spaces / 100 testimonials) and `PRO` (25 / 1,000) plans seeded by migration + `seed_plans` command.

### 2.2 Domain services

| App | Implemented capabilities |
|---|---|
| `workspaces` | Slug derivation/validation, workspace creation, membership add, tenant-scoped 404 helper. |
| `billing` | Plan seeding, FREE subscription provisioning, idempotent webhook-event insert, concurrency-safe space/testimonial quota checks. |
| `spaces` | Space creation with 9 seeded system fields, public-slug freeze on activation, status transitions, restore, field update/creation, custom option validation. |
| `testimonials` | Anonymous submission, rating/choice validation, SHA-256 consent hash, abuse-retention timestamp, submission/edit/moderation revisions, material-edit consent renewal, restore. |
| `widgets` | Public-key generation/rotation, create widget, set spaces/testimonials, single eligibility selector, PII-free public payload serializer. |
| `files` | Asset model with purpose/status/size constraints, soft delete, public-readiness gating. |
| `operations` | Audit logging with PII guard, email enqueue/dispatch with backoff and stale-lock reclaim, daily-stat recompute, retention tasks (purge, scrub, webhook payload purge, outbox redaction, audit purge, orphan cleanup). |

### 2.3 Authentication endpoints

Working at `/api/`:

- `GET /health/`
- `GET /auth/csrf/`
- `POST /auth/register/` — atomically creates user + personal workspace + OWNER membership + FREE subscription.
- `POST /auth/login/` — email-only, case-insensitive.
- `POST /auth/logout/`
- `GET /auth/me/`

OpenAPI schema and Swagger UI are exposed at `/api/schema/` and `/api/docs/`.

### 2.4 Operations and background jobs

- Celery beat schedule for email dispatch, daily stats, nightly stats, soft-delete purge, abuse scrub, webhook payload purge, outbox redaction, audit purge, and orphan-file cleanup.
- Configurable `EMAIL_DISPATCH_INTERVAL_SECONDS` and `ANALYTICS_REFRESH_MINUTES`.
- Retention windows honored: 30-day purge/outbox redaction, 90-day abuse scrub, 180-day webhook payloads, 12-month audit logs, 7-day orphan files.

### 2.5 Widget runtime (skeleton)

`TestimonialSite.Frontend/widgets/src/index.ts` provides a framework-free, async-loaded loader that:

- Finds `[data-testimonial-widget]` mount points.
- Fetches `/api/public/widgets/{key}`.
- Renders a responsive card grid with quote, rating, author, and company.
- Injects scoped styles, handles loading/error/empty states, and avoids HTML injection via `textContent`.

### 2.6 Tooling and CI

- `.github/workflows/ci.yml` runs Ruff, `pip-audit`, Django checks, migrations, MySQL + SQLite tests, OpenAPI validation, Angular tests/build, and widget type-check/build.
- Environment-driven SQLite/MySQL/PostgreSQL settings, CORS/CSRF, DRF throttling, Redis cache, Celery, S3-compatible storage, Sentry (conditional), and Stripe settings scaffolding.
- `pytest` suite: **33 tests passing**.

---

## 3. Partially Done (Backend Exists, Product Does Not)

| Capability | What exists | What is missing |
|---|---|---|
| Space management | Models + create/update/pause/activate/restore/field services | API endpoints, serializers, permissions, Angular list/create/settings/form-builder pages |
| Testimonial collection | Submission + validation + consent + revision services | Public space lookup/submit endpoints, public page, success state, rate limiting/CAPTCHA |
| Testimonial moderation | Status transitions, consent enforcement, edit with consent renewal, restore | Inbox API, favorite/Wall-of-Love actions, delete endpoint, filters/search/sort, Angular inbox |
| Widgets | Eligibility selector, payload serializer, key rotation, create/set services | Public widget endpoint, config schema, layouts/themes, preview, snippet generation, caching |
| Dashboard | `SpaceDailyStat` model + recompute task | Overview/usage/trend APIs, date-range aggregation endpoint, Angular dashboard + charts |
| Account lifecycle | `email_verified_at` field, Django auth URLs | Email verification tokens/flow/enforcement, custom reset templates + emails, account settings UI |
| Emails | Outbox + dispatcher + retry policy | Real templates, event hooks (verify, reset, new testimonial, upgrade, payment failed/cancelled), provider configuration |
| File uploads | `FileAsset` model | Upload/serve endpoints, validation/scanning, storage integration, avatar display |
| Billing | Plans, subscription, webhook dedupe table, quotas | Stripe Checkout, Billing Portal, signature-verified webhook handler, entitlement sync/reconciliation, billing UI |

---

## 4. Remaining Work

### 4.1 Backend HTTP API (P0 — largest blocker)

Implement DRF serializers, viewsets/views, permissions, filtering, and URLs for:

| Area | Required endpoints (PRD §24) |
|---|---|
| Workspace | `GET/PATCH /workspace`, `GET /workspace/usage` |
| Dashboard | `GET /dashboard/overview`, `GET /dashboard/submission-trends` |
| Spaces | List/create/get/update/delete, `POST /spaces/{id}/pause`, `POST /spaces/{id}/activate` |
| Public collection | `GET /public/spaces/{slug}`, `POST /public/spaces/{slug}/testimonials` |
| Testimonials | List/get/patch, publish, unpublish, hide, favorite, Wall of Love, delete |
| Widgets | List/create/get/update/delete, `GET /public/widgets/{publicKey}` |
| Billing | `GET /billing`, `POST /billing/checkout-session`, `POST /billing/portal-session`, `POST /webhooks/stripe` |

Cross-cutting requirements:

- Resolve workspace from the authenticated membership; never trust a client-supplied workspace ID.
- Use explicit request DTOs to prevent mass assignment; camelCase decision required (see Risks).
- Add pagination/filter/search/sort for the inbox (`status`, `space`, `favorite`, `wallOfLove`, `rating`, text search).
- Add public-endpoint throttling, content-size limits, and abuse controls.
- Publish a stable OpenAPI contract for the Angular client.

### 4.2 Public collection experience (P0)

- Public space page: title, subtitle, prompt, branding/theme, responsive layout.
- Dynamic form rendering from `space_form_field` configuration (system + custom fields).
- Rating control only when enabled; validation of required fields and choice keys.
- Separate public-display and social-sharing consent controls with timestamps.
- Humorous/friendly success state with configurable confirmation message and accessible animation/GIF.
- Paused/deleted spaces must return a clear unavailable state and reject submissions.
- SEO metadata and no private configuration leakage.

### 4.3 Angular dashboard (P0)

Replace the Angular CLI placeholder shell (`app.routes.ts` is empty) with:

- Auth: sign-up, sign-in, forgot/reset password, email-verification states.
- Onboarding + workspace profile.
- Dashboard: totals, recent submissions, usage indicators, upgrade banner, submission chart with daily/weekly/monthly range selector.
- Spaces: list, create wizard, settings, form builder, public-page preview, success page with public link.
- Inbox: filters/search/sort, favorite, Wall of Love heart, ellipsis menu (edit/delete/hide/publish), testimonial details.
- Widgets: list, builder with live preview, layout/theme/colors/radius/count/sort/rating/avatar options, copyable JS + iFrame snippets.
- Billing: plan cards, current plan/status/renewal, usage, Upgrade button, success/cancel states.
- Settings: account/security, workspace, deletion/export.

Also needed: an API client/service layer, guards, interceptors, CSRF handling, and shared design system/theme.

### 4.4 Widget builder and delivery (P0)

- Public widget endpoint that returns only eligible (published + consent + active/non-deleted) testimonials, with cache TTL + invalidation on publish/unpublish.
- Configuration schema: layout (`grid`, `list`, `carousel`), light/dark theme, background/text colors, typography presets, card style, border radius, item count, sort order, optional rating/avatar.
- Apply configuration in the runtime; sanitize text/URLs; responsive sizing; graceful API-failure fallback.
- Generate JavaScript and iFrame snippets; expose host allow-list/referrer validation as defense-in-depth.
- Version the runtime/config; support key rotation/revocation; ensure no PII in payloads.

### 4.5 Stripe billing (P0)

- Server-side Checkout Session creation using configured `STRIPE_PRICE_ID_PRO`; validate return URLs.
- Signed webhook verification from the raw body; persist event first, then process idempotently.
- Handle at least `checkout.session.completed`, `customer.subscription.created/updated/deleted`, `invoice.paid`, `invoice.payment_failed`.
- Update local subscription snapshot (`plan`, `status`, period dates, cancel-at-period-end, provider IDs).
- Billing Portal session endpoint.
- Reconciliation job/out-of-order recovery; downgrade policy that preserves data and blocks new resources over limits.
- Ensure browser redirect alone never grants entitlements.

### 4.6 Email and notifications (P0/P1)

- Replace placeholder `_default_email_sender` (subject = template code, body = dict string) with templates and rendered HTML/text.
- Add templates for verification, password reset, new testimonial, subscription upgraded, payment failed, cancellation, and usage warnings.
- Enqueue emails transactionally from registration, submission, moderation, and billing events.
- Enforce email verification before protected dashboard access (per acceptance criteria).
- Add password-reset templates; currently only `registration/login.html` exists, so built-in reset views would fail with `TemplateDoesNotExist`.

### 4.7 File uploads (P1)

- Upload endpoint + storage backend (local/S3), content-type and size validation, optional image scanning.
- Link avatar/logo `FileAsset` records to spaces/testimonials and include safe public URLs.
- Cleanup/retention integration already exists in operations.

### 4.8 Security and production readiness (P0/P1)

- Enforce HTTPS, HSTS, secure/HttpOnly/SameSite cookies, and production `ALLOWED_HOSTS`/secret management.
- Add CSP and widget-safe rendering headers.
- Add public submission rate limiting per IP/space and bot protection.
- Add cross-tenant authorization tests for every new endpoint.
- Add Dockerfiles/compose, deployment docs, backup/restore runbook, and health/readiness probes.
- Configure Sentry/structured logging in deployed environments.

### 4.9 Testing and CI (P0)

- **Fix CI test discovery:** `.github/workflows/ci.yml` runs `python manage.py test`, which finds **0 tests** (the suite is pytest-style; the command exits with code 1 locally). Change to `python -m pytest`.
- Add API tests for every endpoint (auth, tenant isolation, quotas, public submission, moderation, widgets, billing).
- Add frontend unit tests for components/services and E2E tests for the core journey.
- Add Stripe webhook replay/out-of-order tests and public-endpoint abuse tests.
- Add OpenAPI contract/schema snapshot checks.

### 4.10 Phase 2 items (not started, intentionally deferred)

Team members/roles UI, multiple workspaces per user, Wall of Love public page, video testimonials, AI summaries, CMS/eCommerce integrations, automated request emails, widget impression analytics, custom domains, A/B testing.

---

## 5. Functional Requirement Status

Legend: ✅ done end-to-end · 🟡 backend done, product surface missing · ❌ not started

| ID | Requirement | Status | Note |
|---|---|---|---|
| FR-001 | Register with email/password | 🟡 | API done; Angular sign-up missing |
| FR-002 | Verify email | ❌ | Field only; no token/flow/enforcement |
| FR-003 | Sign in / out / reset password | 🟡 | Sign in/out done; reset templates/flow missing |
| FR-004 | Default workspace on signup | ✅ | Atomic provisioning works |
| FR-005 | View/update workspace profile | 🟡 | Tenant helper exists; no API/UI |
| FR-006 | Space CRUD + pause/delete | 🟡 | Services done; no API/UI |
| FR-007 | Unique public URL | 🟡 | Slug generation/freeze done; no public route |
| FR-008 | Configure form fields | 🟡 | Field services done; no API/UI |
| FR-009 | Rating enable/scale | 🟡 | Model + validation done; no API/UI |
| FR-010 | Anonymous view active space | ❌ | Public page/endpoint missing |
| FR-011 | Anonymous submit testimonial | 🟡 | Service done; no public endpoint/page |
| FR-012 | Record consent + timestamp | 🟡 | Enforced in model/service; public submit endpoint missing |
| FR-013 | Block paused/deleted submissions | 🟡 | Service guard exists; endpoint missing |
| FR-014 | Inbox view | ❌ | No API/UI |
| FR-015 | Favorite/edit/hide/publish/delete | 🟡 | Edit/status/soft-delete services exist; favorite/delete API + UI missing |
| FR-016 | Wall of Love | 🟡 | Model flag exists; no action/API/UI |
| FR-017 | Select published testimonials for widget | 🟡 | Eligibility selector implemented; no widget/public API |
| FR-018 | Configure/preview widget | 🟡 | Backend models/services only; no UI/preview |
| FR-019 | JS + iFrame snippets | ❌ | Runtime exists; snippet generation missing |
| FR-020 | Public widget eligible-only response | 🟡 | Selector + payload done; endpoint missing |
| FR-021 | Dashboard totals + recent | ❌ | Stats data exists; no API/UI |
| FR-022 | Daily submission trends | ❌ | Daily stats computed; no API/UI |
| FR-023 | Free plan assigned | ✅ | Done |
| FR-024 | Enforce limits server-side | 🟡 | Quota locks + tests done; endpoints must call them |
| FR-025 | Stripe Checkout | ❌ | Not implemented |
| FR-026 | Idempotent Stripe webhooks | 🟡 | Event dedupe table/service only |
| FR-027 | Billing page | ❌ | Not implemented |
| FR-028 | Transactional emails | 🟡 | Outbox/dispatch only; no real templates/hooks |
| FR-029 | Team members/roles | ❌ | Phase 2 |
| FR-030 | AI summaries/rewrites | ❌ | Phase 2 |

Rough P0 completion: **2 of 24 fully done end-to-end**, ~15 partially implemented at the service/model layer, and 7 not started. The visible product is effectively still ahead.

---

## 6. Recommended Execution Order

1. **Stabilize the contract** — decide snake_case vs camelCase, `/api/` vs `/api/v1/`, and generate the OpenAPI client contract.
2. **Spaces + public collection APIs** — unblock the core journey (create space → share link → submit).
3. **Public collection page** — form rendering, consent, success state.
4. **Inbox/moderation API + UI** — favorite, Wall of Love, edit, hide, publish, delete.
5. **Widgets** — public endpoint, config schema, builder/preview, JS/iFrame snippets, runtime upgrade.
6. **Dashboard analytics** — overview/usage/trends endpoints + cards/chart.
7. **Billing/Stripe** — checkout, webhooks, portal, entitlement reconciliation, billing UI.
8. **Account lifecycle** — email verification, password reset, templates, notification hooks.
9. **Hardening** — public-endpoint abuse controls, cross-tenant tests, deployment/backup/observability.
10. **CI fix and E2E** — switch CI to pytest, add full-journey E2E coverage.

---

## 7. Verification Evidence

| Check | Result |
|---|---|
| `python manage.py check` | ✅ No issues |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `ruff check .` | ✅ All checks passed |
| `python -m pytest -q` | ✅ **33 passed** in ~38.5s (7 collection warnings) |
| `python manage.py test` | ❌ Discovers **0 tests** — CI uses the wrong runner for this suite |
| OpenSpec change `2026-12-08-implement-data-model` | ✅ All tasks checked; archived |
| Frontend routes | ❌ `app.routes.ts` is empty |
| Widget runtime build source | 🟡 Basic grid only; no config/layout/theme support |

Pytest emits `PytestCollectionWarning` for model classes named `Testimonial*` imported into test modules. It is harmless but can be silenced with `__test__ = False` on the models or aliased imports.

---

## 8. Risks, Gaps, and Decisions Needed

1. **No API contract for the frontend.** Existing auth endpoints use snake_case (`email_verified_at`), while the PRD examples use camelCase (`publicSlug`, `createdAtUtc`). Decide before building the Angular client.
2. **Path mismatch.** PRD specifies `/api/v1/...`; implementation mounts at `/api/...`. Choose one and document it.
3. **Duplicate auth routes.** `/accounts/` (Django built-in) and `/api/auth/...` coexist; the built-in reset routes lack templates. Consolidate.
4. **Email verification is not enforced.** The acceptance criteria require unverified accounts to be restricted from protected dashboard functions; currently only the timestamp field exists.
5. **Email sending is a stub.** Dispatcher works, but messages are not real emails and no product events enqueue them.
6. **Stripe package/settings exist but are unused.** No SDK calls anywhere; webhook handling must be verified against real signed payloads.
7. **Widgets can currently render only a card grid.** Layout/theme/config support and the public endpoint are required before the runtime is usable.
8. **Plan-limit counting rule.** Confirm whether pending/published/hidden count and when soft-deleted records stop counting; the service currently enforces a rule, but product copy must match it.
9. **Product decisions still open:** currency/tax, trial/grace period, consent wording/versioning, downgrade behavior for published widgets, and paid price (999 in which currency?).
10. **No deployment artifacts.** No Dockerfile, compose, backup/restore test, or production settings split yet.

---

## 9. Definition of "MVP Done" (remaining checklist)

- [ ] Authenticated user can register, verify email, reset password, and manage a workspace.
- [ ] User can create/configure/pause/delete a Space and copy its public URL.
- [ ] Anonymous visitor can load the branded public page and submit a valid testimonial with consent.
- [ ] Owner can review, favorite, Wall-of-Love, edit, publish, unpublish, hide, and delete testimonials.
- [ ] Owner can build/preview a widget and copy working JS + iFrame snippets.
- [ ] Public widget shows only eligible testimonials with the selected layout/theme.
- [ ] Dashboard shows totals, recent submissions, usage, and a date-filtered trend chart.
- [ ] Free limits are enforced; Stripe Checkout + verified webhooks upgrade to PRO.
- [ ] Billing page reflects the current plan/status and handles success/cancel.
- [ ] Transactional emails are rendered and sent for key lifecycle events.
- [ ] Cross-tenant, public-abuse, and Stripe replay tests pass; CI runs pytest and E2E.
