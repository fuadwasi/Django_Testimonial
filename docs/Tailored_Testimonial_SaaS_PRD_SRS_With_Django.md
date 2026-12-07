# Testimonial SaaS Platform
## Tailored Product Requirements Document (PRD) and System Requirements Specification (SRS)

**Document version:** 1.0  
**Status:** Proposed MVP specification  
**Product type:** Multi-tenant B2B SaaS  
**Primary audience:** Product owner, UX/UI designer, solution architect, backend/frontend engineers, QA, and DevOps  
**Working product name:** TestimonialHub (placeholder; subject to naming and trademark checks)

---

# 1. Executive Summary

TestimonialHub is a multi-tenant SaaS platform that enables businesses, creators, agencies, and service providers to collect customer testimonials, moderate and organize submissions, and publish approved social proof on their websites through embeddable widgets.

Each customer account owns a workspace. A workspace can contain multiple testimonial collection pages called **Spaces**. Each Space has its own public submission URL, branding, form configuration, and testimonial collection. Workspace users manage submissions from a central dashboard and can publish selected testimonials through configurable widgets.

The product will launch with a freemium model:

- **Free:** up to 3 Spaces and 100 testimonials per Space.
- **Pro:** proposed price of 999 per month (currency and tax treatment must be confirmed), up to 25 Spaces and 1,000 testimonials per Space.

The MVP should prioritize the complete customer journey: account registration, workspace setup, Space creation, public collection, moderation, widget generation, and subscription upgrade. Advanced analytics, team collaboration, integrations, AI features, and sophisticated automation should follow after validating demand.

The recommended implementation is a **Django modular monolith** using Python, Django, Django REST Framework (DRF), Django ORM, and a configurable relational database backend (SQLite, MySQL, or PostgreSQL). The dashboard frontend is assumed to remain Angular, while the public widget is a standalone JavaScript/TypeScript bundle. This keeps deployment and operations manageable for an early-stage product.

# 2. Product Vision

Make it simple for every business to turn positive customer experiences into credible, reusable social proof.

The product should reduce the effort required to request testimonials, collect them in a consistent format, obtain publication consent, curate the best submissions, and display them across a business's digital channels.

## Product principles

1. **Frictionless collection:** Customers should be able to submit a testimonial without creating an account.
2. **Trust and consent:** Publication and marketing permissions must be explicit and recorded.
3. **Fast time to value:** A new user should be able to publish their first collection page and widget without technical assistance.
4. **Clear ownership:** Workspace data and subscription entitlements must be isolated and enforceable.
5. **Embeddable anywhere:** Published widgets must not depend on the host website using Angular or any particular CMS.
6. **MVP-first engineering:** Start with a modular monolith and introduce distributed services only when scale or operational requirements justify them.

# 3. Problem Statement

Businesses often collect customer feedback through email, chat, forms, review platforms, and social media. This feedback is fragmented and difficult to organize, obtain permission to publish, and reuse on websites.

The platform addresses these problems by providing:

- A shareable, branded collection page.
- A configurable testimonial submission form.
- A central inbox for reviewing and managing submissions.
- Explicit consent records.
- Public testimonial widgets that can be embedded on external websites.
- Usage limits and subscription management suitable for a freemium SaaS business.

# 4. Target Audience

| Segment | Need | MVP priority |
|---|---|---|
| Freelancers and consultants | Collect client feedback and show it on a portfolio | High |
| SaaS and software companies | Collect customer success stories | High |
| Agencies | Collect and manage client testimonials | High |
| Coaches and course creators | Collect student/client feedback | High |
| Small eCommerce businesses | Collect buyer feedback and display social proof | Medium |
| Larger businesses | Multiple teams, permissions, integrations, and analytics | Later |

# 5. User Personas

## Persona A — Solo business owner

- Runs a consultancy, freelance practice, or small business.
- Has limited technical knowledge.
- Wants a simple public page to collect customer feedback.
- Needs a copy-and-paste widget for an existing website.

**Success outcome:** Creates a Space, shares its URL, receives a testimonial, and embeds it on a website without developer help.

## Persona B — Marketing manager

- Manages social proof for a growing business.
- Needs to review, edit, approve, and organize submissions.
- Wants to control how testimonials appear on the company website.

**Success outcome:** Curates approved testimonials and publishes a consistent widget.

## Persona C — Agency operator

- Manages testimonial collection for multiple brands or clients.
- Needs separation between client workspaces and predictable usage limits.

**Success outcome:** Manages multiple Spaces without data leakage between workspaces.

## Persona D — Testimonial contributor

- Receives a public collection link.
- Wants to submit feedback quickly from a mobile or desktop browser.
- May not want their testimonial displayed publicly.

**Success outcome:** Submits feedback with clear, understandable consent choices and receives confirmation.

# 6. Product Scope and Feature Breakdown

## 6.1 Account and workspace

- Register, sign in, sign out, and reset password.
- Verify email address.
- Create a default workspace during onboarding.
- Store workspace profile and owner information.
- Support one owner per workspace in MVP.
- Design the data model to allow multiple workspace members in a later phase.

## 6.2 Spaces

A Space is a configurable testimonial collection page owned by a workspace.

Fields:

- Name/title.
- Subtitle and optional description.
- Unique public slug.
- Theme and basic branding.
- Configured form fields.
- Rating enabled/disabled and scale.
- Submission status (active/paused).
- Creation and update timestamps.

A Space must have a stable internal ID and a unique public slug. The public URL must not expose sequential database identifiers.

## 6.3 Submission form

Default fields:

- Full name — required.
- Email address — required.
- Testimonial content — required.

Optional configurable fields:

- Company name.
- Job title.
- Website.
- Social profile URL(s).
- Profile photo.
- Custom question fields.
- Rating.

For each configurable field, the Space owner can set enabled/disabled and required/optional where applicable.

MVP custom field types:

- Short text.
- Long text.
- URL.
- Single choice (optional; can be deferred if it complicates form configuration).

Do not allow arbitrary HTML or executable scripts in field definitions or submitted content.

## 6.4 Public collection page

- Publicly accessible without authentication.
- Responsive on mobile, tablet, and desktop.
- Displays Space title, subtitle, prompt/questions, and branding.
- Validates configured fields.
- Displays rating control only when enabled.
- Presents separate consent choices for public display and social sharing.
- Shows a friendly success state after submission.
- Supports a configurable confirmation message.
- Uses a lightweight, accessible success animation; GIFs and memes are optional later enhancements, not MVP dependencies.

## 6.5 Testimonial inbox and moderation

Each submission should display:

- Contributor name and available profile details.
- Email address (private; never exposed in public widgets by default).
- Testimonial text.
- Rating, if submitted.
- Space.
- Submission date.
- Publication consent state.
- Social sharing consent state.
- Moderation/publication status.

Actions:

- Favorite/unfavorite.
- Add/remove from Wall of Love.
- Edit testimonial content and selected profile fields.
- Hide/unhide.
- Publish/unpublish.
- Delete (with confirmation and defined retention behavior).

Recommended status model:

- `Pending`
- `Published`
- `Hidden`
- `Archived` (optional for MVP)

Favorite and Wall of Love should be independent flags, not mutually exclusive statuses. A testimonial can be both favorited and featured on the Wall of Love.

## 6.6 Widget builder

MVP layouts:

- Grid.
- Carousel.
- List.

Card layout can be delivered as a grid variant if that reduces implementation effort.

MVP customization:

- Light/dark theme.
- Background color.
- Text color.
- Basic typography presets.
- Card style.
- Border radius.
- Number of testimonials.
- Sort order.
- Optional rating display.
- Optional avatar display.

The builder must show a preview using the same rendering rules as the published widget.

Generated embed formats:

1. JavaScript snippet — preferred for flexible, responsive widgets.
2. iFrame snippet — fallback for isolation and simpler integration.

Widgets must display only testimonials that are published and have valid public-display consent. Hidden, pending, deleted, and unpublished submissions must never be returned by public widget endpoints.

## 6.7 Dashboard and analytics

MVP overview:

- Total Spaces.
- Total testimonials.
- Published testimonials.
- Pending testimonials.
- Recent submissions.
- Usage against plan limits.

MVP charts:

- Daily submissions for a selected date range.
- Submission trend by week/month (derived from daily aggregation).

Additional useful metrics, subject to implementation cost:

- Publication rate.
- Average rating (only where rating collection is enabled).
- Submissions per Space.
- Widget views (Phase 2; requires privacy-aware view tracking).
- Conversion rate from collection page visits to submissions (Phase 2; requires page-view measurement).

Do not label a metric as a unique customer count unless identity deduplication rules are defined. For MVP, show **unique contributor emails** only if normalized email-based counting is implemented and disclosed.

## 6.8 Billing and subscription

- Free plan assigned on workspace creation.
- One paid plan for MVP.
- Stripe Checkout for upgrade.
- Stripe Billing Portal may be used for self-service cancellation/payment-method changes if configured.
- Webhooks are the source of truth for payment and subscription state.
- Store Stripe customer and subscription identifiers.
- Enforce plan limits in backend services.
- Display current plan, status, renewal date, and usage.

# 7. Functional Requirements

Priority notation: **P0 = Must have for MVP**, **P1 = Should have**, **P2 = Later**.

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | A visitor can register using email and password | P0 |
| FR-002 | A user can verify their email address | P0 |
| FR-003 | A user can sign in, sign out, and reset password | P0 |
| FR-004 | The system creates a default workspace for a new account | P0 |
| FR-005 | A workspace owner can view and update workspace profile | P1 |
| FR-006 | A workspace owner can create, view, update, pause, and delete Spaces | P0 |
| FR-007 | The system generates a unique public URL for each Space | P0 |
| FR-008 | A Space owner can configure supported form fields | P0 |
| FR-009 | A Space owner can enable or disable rating collection and configure its scale | P0 |
| FR-010 | An anonymous visitor can view an active public Space | P0 |
| FR-011 | An anonymous visitor can submit a valid testimonial | P0 |
| FR-012 | The system records submission consent choices and their timestamp | P0 |
| FR-013 | The system prevents submissions to paused or deleted Spaces | P0 |
| FR-014 | A workspace owner can view submissions in an inbox | P0 |
| FR-015 | A workspace owner can favorite, edit, hide, publish, unpublish, and delete submissions | P0 |
| FR-016 | A workspace owner can mark submissions for Wall of Love | P1 |
| FR-017 | Published testimonials can be selected for a widget | P0 |
| FR-018 | A user can configure and preview a widget | P0 |
| FR-019 | The system generates JavaScript and iFrame embed snippets | P0 |
| FR-020 | Public widget endpoints return only eligible published testimonials | P0 |
| FR-021 | Dashboard displays core totals and recent submissions | P0 |
| FR-022 | Dashboard displays daily submission trends | P1 |
| FR-023 | The system assigns the Free plan to new workspaces | P0 |
| FR-024 | The system enforces Space and testimonial limits server-side | P0 |
| FR-025 | A workspace owner can start Stripe Checkout | P0 |
| FR-026 | Stripe webhooks update subscription state idempotently | P0 |
| FR-027 | Billing page displays current plan and subscription status | P0 |
| FR-028 | The system sends essential transactional emails | P1 |
| FR-029 | Workspace members and granular roles are supported | P2 |
| FR-030 | AI-assisted testimonial summaries or rewriting are supported | P2 |

# 8. Non-Functional Requirements

| ID | Area | Requirement / target |
|---|---|---|
| NFR-001 | Performance | Authenticated dashboard APIs should target p95 under 500 ms under normal MVP load, excluding external provider latency |
| NFR-002 | Public page performance | Public collection pages should be lightweight and optimized for Core Web Vitals |
| NFR-003 | Widget performance | Widget script should load asynchronously and avoid blocking the host page |
| NFR-004 | Availability | Initial target: 99.5% monthly service availability, excluding planned maintenance |
| NFR-005 | Scalability | Support horizontal scaling of stateless API instances |
| NFR-006 | Security | Enforce tenant/workspace authorization on every protected data operation |
| NFR-007 | Privacy | Collect only necessary personal data and provide a documented deletion/export process |
| NFR-008 | Accessibility | Target WCAG 2.2 AA for primary account and submission flows |
| NFR-009 | Compatibility | Support current stable versions of Chrome, Edge, Firefox, and Safari |
| NFR-010 | Observability | Centralized structured logs, error tracking, health checks, and basic metrics |
| NFR-011 | Backup | Automated database backups with documented restore testing |
| NFR-012 | Maintainability | Modular code boundaries, automated tests, API documentation, and consistent conventions |
| NFR-013 | Data integrity | Billing webhook processing and key state transitions must be idempotent |
| NFR-014 | Localization | Store timestamps in UTC and render in the user's configured/browser locale |
| NFR-015 | SEO | Public collection pages should have appropriate metadata; private dashboard pages should not be indexed |

# 9. Business Rules

1. A workspace is the billing and data-isolation boundary.
2. A user may own or belong to multiple workspaces in a future version; MVP may create one workspace per user.
3. Every Space belongs to exactly one workspace.
4. Every testimonial belongs to exactly one Space and is indirectly owned by that Space's workspace.
5. A Free workspace may create at most 3 Spaces.
6. A Free Space may store at most 100 testimonials.
7. A Pro workspace may create at most 25 Spaces.
8. A Pro Space may store at most 1,000 testimonials.
9. The plan limits apply to all testimonial records unless the product explicitly defines a different counting rule. Recommended MVP rule: pending, published, and hidden records count toward the limit; deleted records do not count after deletion is finalized.
10. Limit checks must be atomic enough to prevent concurrent submissions from exceeding limits.
11. Only active Spaces accept new submissions.
12. A testimonial is not publicly visible merely because it has been submitted.
13. A testimonial requires explicit public-display consent before publication.
14. Social sharing consent is separate from public-display consent.
15. Email addresses and private contributor data must never appear in public widget responses.
16. A favorite or Wall of Love flag does not override publication or consent requirements.
17. Subscription state is updated from verified Stripe webhooks, not from the browser redirect.
18. A failed or delayed webhook must not grant paid entitlements based only on a success query parameter.
19. Downgrading or cancelling a subscription must not silently delete customer data.
20. If a workspace exceeds its new plan limits after downgrade, existing data remains readable; creation of new resources is blocked until usage is within limits or the plan is upgraded.
21. Currency, tax handling, trial availability, grace period, and cancellation policy must be confirmed before launch.

# 10. User Stories

| ID | As a... | I want... | So that... |
|---|---|---|---|
| US-001 | Visitor | to register and verify my email | I can manage my testimonials |
| US-002 | Workspace owner | to create a Space | I can collect testimonials for a campaign or brand |
| US-003 | Workspace owner | to customize form fields | I can collect relevant customer information |
| US-004 | Customer | to submit a testimonial without signing in | I can provide feedback easily |
| US-005 | Customer | to choose whether my testimonial can be displayed publicly | I control how my feedback is used |
| US-006 | Workspace owner | to review submissions in an inbox | I can moderate feedback |
| US-007 | Workspace owner | to publish selected testimonials | I can display approved social proof |
| US-008 | Workspace owner | to create an embeddable widget | I can show testimonials on my website |
| US-009 | Workspace owner | to see usage and submission statistics | I can understand product activity |
| US-010 | Workspace owner | to upgrade my plan | I can increase my usage limits |

# 11. Acceptance Criteria

## Account registration

- Given a visitor submits valid registration details, when the registration succeeds, then an account and default workspace are created.
- An unverified account cannot access protected dashboard functions unless the product explicitly enables a restricted verification-pending state.
- Duplicate normalized email addresses are rejected with a safe, non-enumerating response.

## Space creation

- Given a workspace is on the Free plan and already owns 3 Spaces, when it requests another Space, then the API rejects the operation with a plan-limit error.
- A successful Space creation generates a unique public slug.
- A paused Space cannot accept submissions.

## Testimonial submission

- A valid submission is stored with its Space/workspace association and server-generated UTC timestamp.
- The public endpoint accepts no workspace ID from the client as an authorization mechanism; the Space is resolved by its public identifier.
- A submission without required public-display consent may be stored as private feedback, but cannot be published. If the business chooses to require consent to submit, that must be explicit in the form configuration and legal review.
- Invalid, oversized, or malformed inputs are rejected.

## Publication and widgets

- Only published testimonials with public-display consent are returned.
- Hidden, pending, unpublished, and deleted testimonials are excluded.
- Widget configuration cannot expose private fields.
- A widget continues to render if the host page uses a different frontend framework.

## Stripe

- Checkout is created server-side for the authenticated workspace.
- A verified webhook updates the subscription.
- Replaying the same webhook event does not duplicate subscription changes.
- Browser return URLs do not independently change entitlements.

# 12. Site Map

```text
Public
├── Landing Page
├── Pricing
├── Sign Up
├── Sign In
├── Forgot Password
├── Public Space Page
│   └── Submission Success
└── Legal
    ├── Privacy Policy
    └── Terms of Service

Application (authenticated)
├── Onboarding
├── Dashboard
├── Spaces
│   ├── Space List
│   ├── Create Space
│   ├── Space Settings
│   ├── Form Builder
│   └── Public Page Preview
├── Testimonials
│   ├── Inbox
│   ├── Testimonial Details
│   └── Wall of Love
├── Widgets
│   ├── Widget List
│   ├── Widget Builder
│   └── Embed Instructions
├── Analytics
├── Billing
└── Settings
    ├── Workspace Profile
    ├── Account Profile
    └── Security
```

# 13. Information Architecture

## Primary navigation

- Overview
- Spaces
- Testimonials
- Widgets
- Analytics (may be a limited dashboard section in MVP)
- Billing
- Settings

## Core object hierarchy

```text
User
└── Workspace
    ├── Subscription
    ├── Spaces
    │   ├── Form Configuration
    │   └── Testimonials
    └── Widgets
        └── Widget Configuration
```

The workspace is the tenant boundary. All tenant-owned records must be queried through a workspace-scoped service/repository pattern. A globally unique ID is not a substitute for authorization.

# 14. User Flows

## 14.1 First-time onboarding

```mermaid
flowchart TD
    A[Visit website] --> B[Register]
    B --> C[Verify email]
    C --> D[Create default workspace]
    D --> E[Open dashboard]
    E --> F[Create first Space]
    F --> G[Configure form and branding]
    G --> H[Preview public page]
    H --> I[Activate Space]
    I --> J[Copy public URL]
    J --> K[Share with customers]
```

## 14.2 Testimonial collection and publication

```mermaid
flowchart TD
    A[Customer opens public Space URL] --> B[Complete form]
    B --> C[Choose consent options]
    C --> D{Validation passes?}
    D -- No --> B
    D -- Yes --> E[Submit testimonial]
    E --> F[Show confirmation]
    F --> G[Submission appears in Inbox]
    G --> H[Owner reviews submission]
    H --> I{Consent to public display?}
    I -- No --> J[Keep private / do not publish]
    I -- Yes --> K[Owner publishes]
    K --> L[Eligible for widget]
```

## 14.3 Upgrade flow

```mermaid
sequenceDiagram
    actor Owner
    participant App
    participant API
    participant Stripe
    Owner->>App: Select Upgrade
    App->>API: Request checkout session
    API->>Stripe: Create Checkout Session
    Stripe-->>API: Checkout URL/session ID
    API-->>App: Checkout URL
    App->>Stripe: Redirect to Checkout
    Owner->>Stripe: Complete payment
    Stripe-->>API: Signed webhook event
    API->>API: Verify, deduplicate, update subscription
    Stripe-->>Owner: Return to application
    Owner->>App: Open billing/dashboard
    App->>API: Get current entitlements
    API-->>App: Updated plan and usage
```

# 15. Dashboard Requirements

## Overview cards

- Total Spaces.
- Total testimonials.
- Published testimonials.
- Pending testimonials.
- Current plan and usage.

## Recent activity

Show the latest submissions with Space name, contributor display name, date, and moderation status. Do not expose unnecessary private information in dashboard summary cards.

## Charts

- Daily submission count.
- Date-range selector.
- Empty state when there is no data.
- Consistent timezone handling.
- Server-side aggregation for larger datasets.

## Usage indicators

Show usage in the form `used / allowed`, for example `2 / 3 Spaces`. Warn the owner before reaching a limit (recommended at 80% and 100%).

# 16. Testimonial Management Requirements

## Inbox

Filters:

- All.
- Pending review.
- Published.
- Hidden.
- Favorited.
- Wall of Love.

Search:

- Contributor name.
- Email (authorized workspace users only).
- Testimonial text.
- Space.

Sorting:

- Newest first (default).
- Oldest first.
- Highest rating.
- Favorites first.

Actions must be authorized server-side and audited where appropriate. Editing a testimonial must not silently alter the original consent record. If material content is changed after consent, define whether renewed consent is required; recommended policy is to require renewed consent when edits materially change the meaning or attribution.

# 17. Widget and Embed Requirements

## Widget lifecycle

1. Owner creates a widget.
2. Owner selects one or more eligible Spaces or a defined testimonial selection.
3. Owner chooses layout and appearance.
4. Preview updates using the selected configuration.
5. Owner saves the widget.
6. System issues a public, non-sequential widget key.
7. Owner copies the JavaScript or iFrame snippet.
8. External website loads the widget.
9. Widget requests eligible public data and renders it.

## Technical requirements

- Use a small standalone JavaScript loader; do not require Angular on the host website.
- Load scripts asynchronously.
- Avoid leaking API secrets in embed code.
- Use a public widget identifier, not a privileged API key.
- Validate widget origin/referrer as an additional abuse-control measure, not as the only authorization mechanism.
- Support responsive sizing.
- Provide graceful fallback if the API is unavailable.
- Sanitize rendered text and URLs.
- Do not render arbitrary HTML submitted by contributors.
- Apply caching to public widget responses with a short, configurable TTL and reliable invalidation on publish/unpublish.
- Version the widget runtime and configuration schema.

## Example embed shape (illustrative)

```html
<div data-testimonial-widget="PUBLIC_WIDGET_KEY"></div>
<script async src="https://cdn.example.com/widget/v1.js"></script>
```

The final snippet and domain are implementation decisions; the public key must be revocable/rotatable.

# 18. Stripe Integration Requirements

- Create Stripe Checkout Sessions on the server.
- Associate Stripe Customer and Subscription IDs with the workspace subscription record.
- Use the selected Stripe Price ID from server-side configuration; never trust a client-supplied amount.
- Verify webhook signatures using the raw request body and configured webhook secret.
- Persist processed event IDs to prevent duplicate processing.
- Handle at least checkout completion, subscription created/updated/deleted, invoice paid, and invoice payment failed events.
- Handle out-of-order events by retrieving the latest subscription state from Stripe when necessary.
- Do not grant entitlements based solely on a successful browser redirect.
- Store monetary values in integer minor units and store ISO currency code.
- Keep test and live Stripe environments separate.

# 19. Subscription Management Requirements

Suggested internal subscription states:

- `Free`
- `Pending`
- `Trialing` (only if trial is offered)
- `Active`
- `PastDue`
- `Canceled`
- `Incomplete`

The application should maintain a local entitlement snapshot for fast authorization decisions, updated through verified Stripe events and reconciliation jobs.

## Downgrade behavior

- Do not delete data when a paid subscription expires or is cancelled.
- If usage exceeds Free limits, existing content remains accessible according to the product's published policy.
- Block creation of new Spaces and submissions that would exceed the applicable limits.
- Clearly explain the limit state and provide an upgrade path.
- Define whether published widgets continue to render after downgrade; recommended MVP policy: existing published widgets remain active but cannot be reconfigured beyond Free entitlements until the account is compliant. This policy must be shown before purchase.

# 20. Notifications and Emails

MVP transactional emails:

- Verify email.
- Password reset.
- New testimonial received (workspace owner notification; configurable later).
- Subscription upgraded.
- Payment failed.
- Subscription cancelled or scheduled to end.
- Usage limit warning (optional P1).

Email requirements:

- Use a transactional email provider.
- Use verified sender domain and SPF/DKIM/DMARC.
- Do not include full sensitive testimonial data in notification emails by default.
- Provide notification preferences where practical.
- Record delivery/provider message identifiers for troubleshooting, without treating provider acceptance as proof of inbox delivery.

# 21. Security and Privacy Requirements

## Authentication

- Use Django authentication and its established password-hashing framework.
- Define a custom Django user model at the beginning of the project, before the first migration, so future account requirements can be supported safely.
- Require email verification.
- Never store or manipulate plaintext passwords; rely on Django password hashers and configure an appropriate production password-hashing policy.
- Use secure, HttpOnly, SameSite cookies for browser sessions where compatible with deployment topology; protect state-changing requests against CSRF.
- If bearer tokens are used, define short access-token lifetimes and secure refresh-token rotation/revocation. Do not store long-lived tokens in localStorage.

## Authorization and tenant isolation

- Resolve the authenticated user's workspace membership server-side.
- Apply workspace scope to every tenant-owned read/write operation.
- Never rely on a client-supplied WorkspaceId to establish access.
- Add automated cross-tenant authorization tests.
- Return non-revealing errors for inaccessible resources.

## Public endpoints

- Rate-limit submissions by IP/Space and apply abuse controls.
- Add bot protection (e.g. CAPTCHA or risk-based challenge) when abuse is detected.
- Validate content length, field types, URLs, and uploaded file types.
- Enforce upload size limits and scan/validate files.
- Prevent mass assignment by using explicit request DTOs.
- Sanitize output and encode text in widgets.
- Consider email verification or confirmation only if spam patterns justify the added friction.

## Data protection

- Encrypt traffic using HTTPS.
- Use managed encryption at rest for database and object storage.
- Store secrets in a secret manager, not source control or app settings committed to repositories.
- Define retention and deletion policies for contributor personal data.
- Support account export/deletion in accordance with applicable law.
- Publish Privacy Policy and Terms before public launch.
- Obtain legal review for consent wording, international privacy obligations, and payment/tax obligations.

## Operational security

- Apply dependency scanning and secret scanning in CI.
- Maintain audit logs for billing changes and sensitive moderation actions.
- Keep backups and periodically test restoration.
- Define incident response and credential rotation procedures.

# 22. Roles and Permission Model

## MVP roles

| Role | Scope | Permissions |
|---|---|---|
| Workspace Owner | One workspace | Full access to Spaces, testimonials, widgets, billing, and workspace settings |
| Public Contributor | One public Space submission | Submit testimonial only; no account required |

The MVP may have only one authenticated workspace owner. However, store ownership through a membership relationship so that team roles can be added without redesigning all tenant relationships.

## Future roles

- Admin: manage workspace resources, but not billing.
- Editor: manage Spaces and testimonials.
- Viewer: read-only access.
- Billing Manager: manage subscription and invoices.

# 23. Database Design

Use Django ORM with normalized relational tables for core business data. The application must support SQLite, MySQL, and PostgreSQL through Django database backends selected by deployment configuration. Use JSON fields only for flexible form/widget configuration and custom answers; validate their schemas at the application boundary. Prefer portable ORM queries and constraints. Avoid vendor-specific SQL, database-specific field types, and raw SQL unless a documented requirement justifies them.

## 23.1 Proposed entities

### Users
- `Id` (GUID, PK)
- `Email`
- `NormalizedEmail`
- `password` (managed by Django authentication; never store or manipulate plaintext passwords)
- `EmailConfirmed`
- `CreatedAtUtc`
- `IsActive`

### Workspaces
- `Id` (GUID, PK)
- `Name`
- `Slug`
- `OwnerUserId` (FK to Users)
- `CreatedAtUtc`
- `UpdatedAtUtc`
- `IsActive`

### WorkspaceMembers
- `Id` (GUID, PK)
- `WorkspaceId` (FK)
- `UserId` (FK)
- `Role`
- `JoinedAtUtc`
- Unique constraint on `(WorkspaceId, UserId)`

### Plans
- `Id` (GUID, PK)
- `Code` (Free, Pro)
- `Name`
- `MonthlyPriceMinor`
- `CurrencyCode`
- `MaxSpaces`
- `MaxTestimonialsPerSpace`
- `IsActive`

### Subscriptions
- `Id` (GUID, PK)
- `WorkspaceId` (FK, unique for MVP)
- `PlanId` (FK)
- `Provider`
- `ProviderCustomerId`
- `ProviderSubscriptionId`
- `Status`
- `CurrentPeriodStartUtc`
- `CurrentPeriodEndUtc`
- `CancelAtPeriodEnd`
- `UpdatedAtUtc`

### Spaces
- `Id` (GUID, PK)
- `WorkspaceId` (FK)
- `Name`
- `Title`
- `Subtitle`
- `PublicSlug` (unique)
- `ThemeConfigJson`
- `FormConfigJson`
- `RatingEnabled`
- `RatingMin`
- `RatingMax`
- `Status`
- `CreatedAtUtc`
- `UpdatedAtUtc`

### Testimonials
- `Id` (GUID, PK)
- `SpaceId` (FK)
- `ContributorName`
- `ContributorEmail`
- `CompanyName` (nullable)
- `JobTitle` (nullable)
- `WebsiteUrl` (nullable)
- `ProfileImageObjectKey` (nullable)
- `Content`
- `Rating` (nullable)
- `CustomAnswersJson` (nullable)
- `PublicDisplayConsent`
- `PublicDisplayConsentAtUtc`
- `SocialSharingConsent`
- `SocialSharingConsentAtUtc`
- `Status`
- `IsFavorite`
- `IsWallOfLove`
- `SubmittedAtUtc`
- `UpdatedAtUtc`
- `DeletedAtUtc` (nullable; soft delete if selected)

### Widgets
- `Id` (GUID, PK)
- `WorkspaceId` (FK)
- `Name`
- `PublicKey` (unique, random and non-sequential)
- `ConfigurationJson`
- `IsActive`
- `CreatedAtUtc`
- `UpdatedAtUtc`

### WidgetSpaces
- `WidgetId` (FK)
- `SpaceId` (FK)
- Composite PK `(WidgetId, SpaceId)`

### Files
- `Id` (GUID, PK)
- `WorkspaceId` (FK)
- `OwnerEntityType`
- `OwnerEntityId`
- `ObjectKey`
- `ContentType`
- `SizeBytes`
- `CreatedAtUtc`

### StripeWebhookEvents
- `Id` (GUID, PK)
- `ProviderEventId` (unique)
- `EventType`
- `ReceivedAtUtc`
- `ProcessedAtUtc` (nullable)
- `ProcessingStatus`
- `ErrorSummary` (nullable)

### AuditLogs
- `Id` (GUID, PK)
- `WorkspaceId` (FK, nullable for system events)
- `ActorUserId` (nullable)
- `Action`
- `EntityType`
- `EntityId`
- `OccurredAtUtc`
- `MetadataJson` (avoid storing secrets or unnecessary personal data)

## 23.2 Relationships

- User to Workspace: one-to-many through WorkspaceMembers; MVP may create one owned workspace per user.
- Workspace to WorkspaceMembers: one-to-many.
- Workspace to Spaces: one-to-many.
- Workspace to Subscription: one-to-one for MVP.
- Plan to Subscriptions: one-to-many.
- Space to Testimonials: one-to-many.
- Workspace to Widgets: one-to-many.
- Widget to Space: many-to-many through WidgetSpaces.
- Workspace to Files: one-to-many.
- Workspace to AuditLogs: one-to-many.

## 23.3 ER diagram

```mermaid
erDiagram
    USERS ||--o{ WORKSPACE_MEMBERS : joins
    WORKSPACES ||--o{ WORKSPACE_MEMBERS : has
    USERS ||--o{ WORKSPACES : owns
    WORKSPACES ||--o{ SPACES : contains
    WORKSPACES ||--|| SUBSCRIPTIONS : has
    PLANS ||--o{ SUBSCRIPTIONS : defines
    SPACES ||--o{ TESTIMONIALS : receives
    WORKSPACES ||--o{ WIDGETS : owns
    WIDGETS ||--o{ WIDGET_SPACES : selects
    SPACES ||--o{ WIDGET_SPACES : included_in
    WORKSPACES ||--o{ FILES : stores
    WORKSPACES ||--o{ AUDIT_LOGS : records

    USERS {
      guid Id PK
      string Email
      boolean EmailConfirmed
    }
    WORKSPACES {
      guid Id PK
      guid OwnerUserId FK
      string Name
      string Slug
    }
    WORKSPACE_MEMBERS {
      guid Id PK
      guid WorkspaceId FK
      guid UserId FK
      string Role
    }
    PLANS {
      guid Id PK
      string Code
      int MaxSpaces
      int MaxTestimonialsPerSpace
    }
    SUBSCRIPTIONS {
      guid Id PK
      guid WorkspaceId FK
      guid PlanId FK
      string ProviderSubscriptionId
      string Status
    }
    SPACES {
      guid Id PK
      guid WorkspaceId FK
      string PublicSlug
      string Status
    }
    TESTIMONIALS {
      guid Id PK
      guid SpaceId FK
      string ContributorEmail
      string Content
      int Rating
      string Status
      boolean PublicDisplayConsent
    }
    WIDGETS {
      guid Id PK
      guid WorkspaceId FK
      string PublicKey
      string ConfigurationJson
    }
    WIDGET_SPACES {
      guid WidgetId FK
      guid SpaceId FK
    }
    FILES {
      guid Id PK
      guid WorkspaceId FK
      string ObjectKey
    }
    AUDIT_LOGS {
      guid Id PK
      guid WorkspaceId FK
      string Action
      datetime OccurredAtUtc
    }
```

## 23.4 Index and data considerations

Recommended indexes:

- `WorkspaceMembers(WorkspaceId, UserId)` unique.
- `Spaces(WorkspaceId, Status)`.
- `Spaces(PublicSlug)` unique.
- `Testimonials(SpaceId, SubmittedAtUtc DESC)`.
- `Testimonials(SpaceId, Status, SubmittedAtUtc DESC)`.
- `Testimonials(SpaceId, IsFavorite, SubmittedAtUtc DESC)`.
- `Widgets(PublicKey)` unique.
- `Subscriptions(ProviderSubscriptionId)` unique where not null.
- `StripeWebhookEvents(ProviderEventId)` unique.

Use UTC timestamps. Define maximum lengths and database constraints. Evaluate full-text search only when basic indexed search becomes insufficient.

## 23.5 Database portability and provider-specific considerations

- Keep the core schema compatible with all three supported engines.
- Use Django model fields and ORM APIs as the default data-access mechanism.
- Treat JSONField, partial/conditional indexes, case-insensitive search, generated columns, and advanced constraints as portability-sensitive; verify each feature against the minimum supported versions of SQLite, MySQL, and PostgreSQL.
- Avoid relying on SQLite-only behavior in development that would differ in production.
- Run migration checks and integration tests against the chosen production database in CI or staging.
- Use the production database engine for concurrency-sensitive tests, transaction behavior, webhook idempotency, and quota enforcement.
- For a multi-user hosted SaaS with concurrent writes, prefer PostgreSQL or MySQL over SQLite.

# 24. API Design

Base path: `/api/v1`

Use consistent response envelopes, validation errors, pagination, and correlation IDs. Use DTOs rather than exposing persistence entities.

## 24.1 Authentication

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/auth/register` | Register account |
| POST | `/auth/login` | Sign in |
| POST | `/auth/logout` | Sign out |
| POST | `/auth/forgot-password` | Request reset |
| POST | `/auth/reset-password` | Reset password |
| POST | `/auth/verify-email` | Verify email |

## 24.2 Workspace and dashboard

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/workspace` | Get current workspace |
| PATCH | `/workspace` | Update workspace |
| GET | `/dashboard/overview` | Get dashboard totals |
| GET | `/dashboard/submission-trends` | Get time-series data |
| GET | `/workspace/usage` | Get plan usage and limits |

## 24.3 Spaces

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/spaces` | List Spaces |
| POST | `/spaces` | Create Space |
| GET | `/spaces/{spaceId}` | Get Space |
| PUT | `/spaces/{spaceId}` | Update Space |
| DELETE | `/spaces/{spaceId}` | Delete/archive Space |
| POST | `/spaces/{spaceId}/pause` | Pause Space |
| POST | `/spaces/{spaceId}/activate` | Activate Space |

## 24.4 Public collection

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/public/spaces/{slug}` | Get public Space configuration |
| POST | `/public/spaces/{slug}/testimonials` | Submit testimonial |

Public responses must omit private configuration and internal identifiers that are not needed by the form.

## 24.5 Testimonials

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/testimonials` | Search/list workspace testimonials |
| GET | `/testimonials/{id}` | Get details |
| PATCH | `/testimonials/{id}` | Edit allowed fields |
| POST | `/testimonials/{id}/publish` | Publish |
| POST | `/testimonials/{id}/unpublish` | Unpublish |
| POST | `/testimonials/{id}/hide` | Hide |
| POST | `/testimonials/{id}/favorite` | Favorite |
| DELETE | `/testimonials/{id}` | Delete |

Use query parameters for pagination, filtering, and sorting, e.g. `?spaceId=...&status=Pending&page=1&pageSize=20`.

## 24.6 Widgets

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/widgets` | List widgets |
| POST | `/widgets` | Create widget |
| GET | `/widgets/{widgetId}` | Get widget |
| PUT | `/widgets/{widgetId}` | Update widget |
| DELETE | `/widgets/{widgetId}` | Delete widget |
| GET | `/public/widgets/{publicKey}` | Get public widget configuration/data |

The public widget endpoint must return only display-safe fields and eligible testimonials.

## 24.7 Billing

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/billing` | Get plan and subscription |
| POST | `/billing/checkout-session` | Create Stripe Checkout Session |
| POST | `/billing/portal-session` | Create Stripe Billing Portal session |
| POST | `/webhooks/stripe` | Receive Stripe webhook |

The webhook endpoint is authenticated by Stripe signature verification rather than user session authentication.

## 24.8 Request and response examples

### Create Space

Request:

```json
{
  "name": "Customer Stories",
  "title": "Share your experience",
  "subtitle": "We would love to hear from you.",
  "ratingEnabled": true,
  "ratingMin": 1,
  "ratingMax": 5
}
```

Response:

```json
{
  "id": "c1d4d4b5-9a20-4b0c-9c61-11a1d0a00001",
  "name": "Customer Stories",
  "publicSlug": "customer-stories-a8f31",
  "publicUrl": "https://example.com/s/customer-stories-a8f31",
  "status": "Active",
  "createdAtUtc": "2026-12-07T09:00:00Z"
}
```

### Submit testimonial

Request:

```json
{
  "fullName": "Jane Doe",
  "email": "jane@example.com",
  "companyName": "Example Ltd",
  "content": "The service was excellent and the team was very helpful.",
  "rating": 5,
  "publicDisplayConsent": true,
  "socialSharingConsent": false,
  "customAnswers": []
}
```

Response:

```json
{
  "submissionId": "a1d4d4b5-9a20-4b0c-9c61-11a1d0a00002",
  "status": "Pending",
  "message": "Thank you for sharing your experience."
}
```

### Create checkout session

Request:

```json
{
  "planCode": "PRO",
  "successUrl": "https://app.example.com/billing/success",
  "cancelUrl": "https://app.example.com/billing"
}
```

Response:

```json
{
  "checkoutUrl": "https://checkout.stripe.com/...",
  "sessionId": "cs_test_example"
}
```

The API must validate allowed return URLs against configured application origins. The client must not supply a price or amount.

# 25. System Architecture

## 25.1 Recommended architecture: Django modular monolith

Organize the Django project into separate apps/modules such as `accounts`, `workspaces`, `spaces`, `testimonials`, `widgets`, `billing`, `analytics`, and `notifications`. These are logical boundaries inside one deployable application, not separate microservices.

### Configurable database requirement

The database engine must be selected per environment through environment variables or deployment configuration. The application must not require code changes when switching among SQLite, MySQL, and PostgreSQL. Django settings should map the selected provider to the corresponding Django database backend and read connection details from environment configuration. Keep separate development, test, staging, and production settings while sharing the same application models and business rules.

- SQLite backend: local development and lightweight/single-instance use.
- MySQL backend: supported production alternative.
- PostgreSQL backend: recommended production default.
- Database credentials must be stored in a secret manager or protected environment variables.
- Database switching is not a data-migration feature by itself. Moving an existing deployment between engines requires a planned export/import, validation, and cutover process.

### Django runtime components

- Django + Django REST Framework for application and REST API endpoints.
- Django ORM and Django migrations for persistence and schema evolution.
- Django authentication and permissions for account/session foundations.
- A production WSGI or ASGI server behind a reverse proxy/load balancer.
- Celery + Redis for asynchronous tasks when background workload justifies it.


Start with one Django project deployment organized as a modular monolith with clearly separated Django apps. This keeps operational complexity low while preserving boundaries that can be extracted later if needed.

```mermaid
flowchart TB
    Browser[Angular Web Application]
    Public[Public Collection Pages]
    External[External Customer Websites]
    CDN[CDN / Static Asset Hosting]
    API[Django + Django REST Framework API]
    Widget[Standalone Widget Runtime]
    DB[(SQLite / MySQL / PostgreSQL)]
    Cache[(Redis - optional)]
    Storage[(Object Storage)]
    Stripe[Stripe]
    Email[Transactional Email Provider]
    Monitor[Logs / Metrics / Error Tracking]

    Browser --> API
    Public --> API
    External --> CDN
    CDN --> Widget
    Widget --> API
    API --> DB
    API --> Cache
    API --> Storage
    API <--> Stripe
    API --> Email
    API --> Monitor
```

## 25.2 Backend modules

Suggested logical modules:

- Identity and Access (Django authentication).
- Workspace and Membership.
- Plans and Entitlements.
- Space Management.
- Public Submission.
- Testimonial Moderation.
- Widget Management and Public Delivery.
- Billing and Stripe Integration.
- Notifications.
- Analytics and Reporting.
- Audit and Operations.

Modules may share the same deployment and database initially, but should have clear ownership of business rules and application services.

## 25.3 Frontend applications

1. **Angular application:** authenticated dashboard and administration.
2. **Public collection page:** can initially be an Angular route with a lightweight public layout, or a separately optimized frontend if performance/SEO needs justify it.
3. **Widget runtime:** independent JavaScript bundle, not an Angular application dependency. It should be small, versioned, and isolated from host page styles.

## 25.4 Data and infrastructure

- SQLite, MySQL, or PostgreSQL: transactional source of truth, selected through environment-based Django settings. PostgreSQL is the recommended production default.
- Object storage: profile photos and uploaded assets.
- Redis: optional cache, rate-limit coordination, or distributed locks when required.
- CDN: serve widget runtime and static assets.
- Background processing: start with a hosted background worker for email and webhook retries; adopt a durable queue when volume/requirements justify it.
- Observability: structured logs, traces, metrics, exception tracking, and health endpoints.

# 26. MVP Definition

## Must Have (P0)

- Registration, login, email verification, password reset.
- Workspace creation and tenant isolation.
- Free plan and plan entitlement model.
- Space CRUD and public URL.
- Configurable basic form fields.
- Public testimonial submission and consent capture.
- Inbox with review, edit, publish, unpublish, hide, favorite, and delete.
- Basic widget builder and preview.
- JavaScript and iFrame embeds.
- Dashboard totals and recent submissions.
- Stripe Checkout and verified webhook processing.
- Backend-enforced plan limits.
- Basic transactional emails.
- Logging, error handling, backups, and security controls.

## Should Have (P1)

- Wall of Love.
- Daily submission chart.
- Widget layout and theme customization.
- Usage warning notifications.
- Stripe Billing Portal.
- Basic audit history.
- Upload profile photo.
- Submission spam controls and CAPTCHA.
- Workspace export and deletion workflow.

## Nice to Have (P2)

- Team members and granular permissions.
- Multiple workspaces per user.
- Video testimonials.
- AI-assisted content cleanup/summarization.
- Integrations with Shopify, WooCommerce, nopCommerce, WordPress, Webflow, and Zapier.
- Automated testimonial request emails.
- Advanced analytics and widget impression tracking.
- Custom domains and white-label branding.
- Review imports from third-party platforms, subject to their APIs and terms.
- A/B testing and conversion analytics.

# 27. Development Roadmap

## Phase 1 — MVP

1. Product foundation, UX flows, and design system.
2. Identity, workspace, and plan/entitlement foundation.
3. Space management and public form configuration.
4. Public submission and consent handling.
5. Testimonial inbox and moderation.
6. Widget configuration, preview, and embed runtime.
7. Stripe Checkout, webhooks, and billing page.
8. Dashboard, notifications, security hardening, and QA.
9. Production deployment, monitoring, backup/restore test, and launch.

## Phase 2 — Growth

- Wall of Love public pages.
- Team collaboration and roles.
- Video testimonials.
- Better analytics and widget impression tracking.
- Automated email requests and reminders.
- CMS/eCommerce integrations.
- Custom branding and domains.
- Self-service billing portal and invoices.

## Phase 3 — Scale

- Advanced multi-workspace agency support.
- High-volume event processing and durable queues.
- More sophisticated analytics and conversion attribution.
- AI-assisted moderation and content tools.
- Integration marketplace and public developer API.
- Regional hosting/data residency options if commercially required.
- Service extraction only where independently scaling modules justify it.

# 28. Risks and Assumptions

| Risk / assumption | Impact | Mitigation / decision |
|---|---|---|
| Price `999` has no specified currency | Commercial and Stripe configuration ambiguity | Confirm currency, tax, and price display before checkout implementation |
| Consent wording may not satisfy all target markets | Legal/privacy exposure | Legal review and versioned consent text |
| Public forms may attract spam | Data quality and cost | Rate limits, abuse detection, CAPTCHA when needed |
| Widget scripts may conflict with host websites | Rendering failures | Isolated CSS, careful DOM usage, iFrame fallback |
| Tenant filtering may be missed in an API path | Critical data leakage | Centralized tenant resolution and cross-tenant tests |
| Stripe events can be duplicated or delayed | Incorrect entitlements | Idempotency, event persistence, reconciliation |
| Usage limits may be exceeded under concurrent requests | Revenue leakage | Atomic quota checks/transactions |
| Too many customization options delay MVP | Longer time to market | Restrict initial themes and field types |
| Video uploads increase storage/transcoding complexity | Cost and delivery complexity | Defer video to Phase 2 |
| Analytics definitions are unclear | Misleading metrics | Define each metric and counting rule before implementation |

## Assumptions requiring confirmation

- The product is initially web-based and desktop/mobile responsive.
- The initial paid plan is monthly.
- `999` is a placeholder amount until currency is confirmed.
- Free and Pro plan limits are as specified in the source requirement.
- Each workspace has one owner in MVP.
- Contributors do not need accounts.
- Public display requires explicit consent.
- The first release targets an international audience, but launch jurisdictions are not yet confirmed.

# 29. Suggested Technology Stack

| Layer | Recommendation | Rationale |
|---|---|---|
| Frontend dashboard | Angular | Structured admin workflows; retained as the assumed frontend choice from the tailored proposal |
| Public form | Angular public route initially | Reuse validation and design components; optimize separately if required |
| Widget | Vanilla TypeScript/JavaScript bundle | Small, framework-independent embed |
| Backend | Python + Django | Mature batteries-included framework with admin, security, ORM, and migrations |
| API | Django REST Framework | Serializer validation, permissions, pagination, and API tooling |
| ORM | Django ORM | Database abstraction, relationships, query API, and migrations |
| Database | SQLite / MySQL / PostgreSQL | Configurable through environment-specific Django settings; PostgreSQL recommended for production |
| Authentication | Django Authentication | Built-in user, password hashing, sessions, permissions, and extensibility |
| Cache / broker | Redis, introduced when justified | Useful for caching, Celery task brokering, and distributed rate limiting |
| Background tasks | Celery | Asynchronous email, retries, scheduled cleanup, and reconciliation tasks; can be deferred for a very small MVP |
| Storage | Azure Blob Storage or Amazon S3 | Durable object storage for profile images |
| Payments | Stripe Billing and Checkout | Subscription lifecycle and payment processing |
| Email | Postmark, SendGrid, or Amazon SES | Transactional email delivery |
| Hosting | AWS, Azure, or another Python-compatible managed platform | Deploy Django using a production WSGI/ASGI server; choose based on cost, region, and operational familiarity |
| CDN | Azure Front Door/CDN or CloudFront | Deliver widget assets close to external websites |
| CI/CD | YAML-based pipeline | Repeatable build, test, security scan, and deployment |
| Monitoring | OpenTelemetry-compatible stack, Sentry, or cloud-native monitoring | Logs, traces, metrics, and diagnostics |
| Error tracking | Sentry or equivalent | Frontend/backend exception visibility |

### Architecture guidance

- Use a modular monolith; do not start with microservices.
- Keep the API stateless where possible.
- Use Django ORM and a relational database for subscriptions, ownership, Spaces, testimonials, and permissions.
- Create a custom Django user model before the initial database migration; changing user models after production data exists is significantly more difficult.
- Select the database backend through environment configuration; do not hard-code a provider in business logic.
- Run the same automated test suite against SQLite and the selected production database. For production readiness, run migrations and integration tests against the actual production engine.
- PostgreSQL is the recommended default for production due to its robust concurrency, indexing, and JSON capabilities; MySQL remains a supported production option. SQLite is best suited to local development, automated tests, prototypes, and low-write single-instance deployments.
- Do not assume SQLite has the same concurrent-write behavior as PostgreSQL or MySQL. Avoid using SQLite for a multi-instance or write-heavy production deployment.
- Keep schema design portable: use standard Django model fields, supported constraints, and ORM expressions; verify behavior across all supported engines. Some constraint, index, JSON, and migration capabilities differ by database version.
- Store images in object storage, not as database blobs.
- Use background processing for email and retryable integration tasks.
- Add Redis only when there is a concrete caching or coordination requirement.
- Keep widget delivery independent from dashboard deployment.
- Use database migrations and automated integration tests in CI.

# 30. Future Enhancements

Potential inspiration areas (not commitments to copy competitor features):

| Product/reference | Capability area to study | Potential direction |
|---|---|---|
| Testimonial.to | Collection flows and video testimonials | Video/audio collection and shareable testimonial pages |
| Senja | Testimonial management and display | Flexible testimonial organization and widgets |
| Famewall | Social proof walls | Public Wall of Love and curated collections |
| Trustpilot | Review trust and business reputation | Verified review workflows and transparent moderation |
| Google Reviews | External review ecosystem | Approved integrations/imports where APIs and terms permit |

Additional future opportunities:

- Automated testimonial requests after a purchase or completed service.
- Integrations with eCommerce order events.
- nopCommerce plugin for order-triggered testimonial requests and widget placement.
- Shopify and WooCommerce integrations.
- Review request campaigns with email templates.
- Video transcription and subtitle generation.
- AI-assisted categorization and sentiment insights, with human review.
- Multi-language collection pages.
- Custom domains and branded submission URLs.
- Public API and webhooks for customer integrations.

# 31. Product Analytics and Success Metrics

The MVP should measure whether users successfully reach the core value proposition.

## Activation

- Percentage of registered users who create a first Space.
- Time from registration to first active Space.
- Percentage of users who share a Space URL.

## Engagement

- Active workspaces per week/month.
- Testimonials submitted per active workspace.
- Percentage of submissions reviewed.
- Percentage of eligible testimonials published.
- Widgets created per workspace.

## Monetization

- Free-to-paid conversion rate.
- Monthly recurring revenue (MRR).
- Paid workspace churn.
- Failed payment rate.
- Average revenue per paying workspace.

## Reliability

- Public submission success rate.
- Widget API availability and latency.
- Stripe webhook processing delay/failure rate.
- API error rate.
- Backup restoration success.

Do not introduce tracking that collects unnecessary personal data. Publish an appropriate privacy notice and define retention periods.

# 32. UX/UI Design Requirements

- Responsive layouts for desktop, tablet, and mobile.
- Consistent navigation and reusable components.
- Clear empty states for new workspaces, Spaces, inboxes, and widgets.
- Inline validation with actionable error messages.
- Confirmation for destructive actions.
- Autosave only where data-loss and conflict behavior are defined; otherwise use explicit Save actions.
- Preview public Space pages before activation.
- Make plan limits visible before the user reaches them.
- Accessible keyboard navigation, focus states, labels, and contrast.
- Distinguish private, pending, published, and hidden testimonial states visually and textually.
- Provide a clear consent explanation on public forms.

# 33. Testing and Quality Strategy

## Unit tests

- Plan entitlement calculations.
- Space and testimonial business rules.
- Consent and publication eligibility.
- Subscription state mapping.
- Widget configuration validation.

## Integration tests

- Tenant-scoped data access.
- Registration and authentication flows.
- Space creation and plan limits.
- Public testimonial submission.
- Moderation and publication.
- Stripe webhook signature/idempotency handling.
- Public widget data filtering.

## End-to-end tests

- Register → create Space → submit testimonial → publish → create widget.
- Free plan limit reached → upgrade → paid entitlement applied.
- Subscription cancellation/downgrade → data remains safe and access policy is enforced.

## Security tests

- Cross-tenant access attempts.
- IDOR/resource authorization.
- Stored/reflected XSS in testimonial content.
- CSRF and session security.
- Rate-limit behavior.
- Upload validation.
- Webhook signature validation and replay handling.

# 34. Deployment and Operations

Recommended environments:

- Development.
- Staging.
- Production.

Release requirements:

- Automated build and test.
- Database migration review and controlled execution.
- Secret management outside source control.
- Health/readiness endpoints.
- Structured logs with correlation IDs.
- Error and latency monitoring.
- Database backup schedule and restore test.
- Rollback plan for application deployment and database changes.
- Separate Stripe test/live keys and webhook endpoints.
- Domain, TLS, DNS, email authentication, and CDN configuration.

# 35. Open Decisions Before Development

These decisions materially affect UX, billing, data model, and estimates. They should be resolved during product discovery.

| Decision | Recommended MVP default | Owner |
|---|---|---|
| Product name/domain | Temporary working name until brand validation | Product |
| Currency for 999/month | Confirm launch market and currency; do not assume BDT/USD | Business |
| Tax/VAT handling | Stripe Tax or documented manual approach after legal/accounting review | Business |
| Workspace model | One default workspace per user; schema supports memberships | Product/Architecture |
| Consent required to submit? | Submission allowed, but publication requires explicit consent | Product/Legal |
| Rating scale | 1–5 stars | Product |
| Custom field types | Short text, long text, URL | Product |
| Deletion | Soft-delete initially with documented retention/purge policy | Product/Engineering |
| Free plan widget branding | Decide whether a small platform attribution is shown | Business |
| Downgrade behavior | Preserve data; block over-limit creation; define existing widget behavior | Business |
| Video testimonials | Phase 2 | Product |
| Public page SEO | Indexable only if the owner explicitly enables it and consent rules are met | Product |
| Email provider | Select based on deliverability, pricing, and region | Engineering |
| Hosting provider | Choose after a cost/region/operations comparison | Engineering |

# 36. MVP Definition of Done

The MVP is ready for a controlled public launch when:

1. A new user can register, verify email, and access a workspace.
2. The user can create and configure a Space within plan limits.
3. A customer can submit a testimonial without creating an account.
4. Consent is captured and stored with the submission.
5. The owner can review and manage submissions.
6. Only eligible, published testimonials appear in widgets.
7. The owner can generate and use an embed on a non-Angular test website.
8. Free and Pro entitlements are enforced by the backend.
9. Stripe Checkout and webhook lifecycle tests pass.
10. Cross-tenant security tests pass.
11. Core user journeys pass end-to-end tests.
12. Monitoring, backups, restore procedures, privacy policy, and terms are in place.
13. The product has been tested on supported desktop and mobile browsers.
14. No known critical or high-severity security issue remains unresolved.

---

## Final Product Recommendation

Build the first release around one measurable outcome:

**A business can create a testimonial collection page, receive customer testimonials, approve them, and publish them on its website without developer assistance.**

Everything not required to deliver that outcome should be evaluated for Phase 2. This keeps the first release focused, commercially testable, and achievable with a small engineering team.
