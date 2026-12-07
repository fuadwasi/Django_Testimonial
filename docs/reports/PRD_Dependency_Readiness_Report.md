# PRD/SRS Dependency & Readiness Review — TestimonialHub

**Review date:** 2026-12-07
**Reviewed document:** `docs/Tailored_Testimonial_SaaS_PRD_SRS_With_Django.md` (v1.0, proposed MVP)
**Repository:** `C:\00_WorkingDir\LnD\TestimonialSite`
**Branch / commit:** `dev/initialize` @ `83d8dcb`
**Review type:** Dependency inventory, version currency, stack-area readiness, and PRD gap analysis
**Method:** Static inspection of the repository plus executed checks (`pip check`, `manage.py check`, `manage.py check --deploy`, Django tests, Angular unit tests, `npm audit`, `npm ls`) and PyPI/npm registry version lookups.

> **Dependency resolution update (2026-12-07 18:07 +06:00):** the gaps in §5 have been addressed; the revised matrix is below and full evidence is in §11. Django is now pinned to **6.0.11** because Django 6.1 requires MySQL 8.4+, while the provided local server is MySQL 8.0.46.

---

## 1. Executive Summary

The project is a clean, up-to-date **scaffold**, not yet an implementation of the product. Both chosen stacks are current and internally consistent:

| Area | Status | Summary |
|---|---|---|
| Backend stack health | 🟢 Healthy | 22 pinned runtime packages (Django 6.0.11), current for the MySQL 8.0 target; `pip check` clean; Django system checks pass |
| Frontend stack health | 🟢 Healthy | Angular 22.3.x, 17 direct dependencies (9 prod / 8 dev), `npm audit` reports **0 vulnerabilities** |
| Test baseline | 🟢 Passing | Django: 3/3 tests pass. Angular: 2/2 unit tests pass |
| Feature coverage vs. PRD P0 | 🔴 Early | **0 of 24** P0 functional requirements fully met; **2 partial** (FR-001, FR-003); 22 not started |
| API coverage vs. PRD §24 | 🔴 Early | 3 of 38 PRD endpoints exist (all differ in path/contract); 3 extra scaffolding endpoints |
| Data model vs. PRD §23 | 🔴 Early | 1 of 12 entities exists, and it diverges from the specified schema |
| PRD-required runtime dependencies | 🟡 Partial | ~4 of 16 capability areas have their dependencies installed (web/API/auth/CORS); payments, DB drivers, storage, email, async, observability, docs are absent |
| Production readiness | 🔴 Not ready | `check --deploy` fails (1 error, 6 warnings): dev email backend, DEBUG on, insecure secret, no HTTPS/HSTS/secure cookies, SQLite-only, no CI/observability |

**Bottom line:** nothing in the current dependency set needs to be removed or urgently upgraded. The gap is almost entirely **missing dependencies and missing modules** required by the PRD, plus one **time-sensitive schema decision** (the custom user model) that should be finalized before domain models and production data exist.

---

## 2. What Currently Exists

```text
TestimonialSite.Api/
├── config/              settings.py, urls.py, asgi.py, wsgi.py
├── accounts/            models.py (User pass-through), admin.py, views.py, urls.py, tests.py
│   └── migrations/      0001_initial.py (auth user only)
├── templates/registration/login.html   (Django built-in auth HTML login)
├── requirements.txt     (7 pinned packages)
├── .env.example         (5 variables)
└── manage.py

TestimonialSite.Frontend/
├── src/app/             app.ts, app.html (CLI placeholder), app.routes.ts (empty), app.config.ts
├── src/main.ts, index.html, styles.scss
├── angular.json         (single app target: browser build, dev server, vitest)
├── package.json / package-lock.json
└── README.md
```

- Product code volume is minimal: `accounts/views.py` is 95 lines, `accounts/tests.py` 54 lines, and the frontend contains 9 files, all default Angular generated content (welcome page + 2 specs).
- The Angular route table is empty; the app shell still renders the Angular welcome page.
- The database (`db.sqlite3`) is gitignored and contains only Django auth tables.
- No CI workflow, Dockerfile, Python lint/format config, OpenAPI schema, or environment-specific settings module exists.

---

## 3. Backend Dependencies

### 3.1 Installed (declared in `TestimonialSite.Api/requirements.txt`)

All versions were compared with the latest release on PyPI on 2026-12-07.

| Package | Declared / Installed | Latest | Status | Role in PRD |
|---|---|---|---|---|
| Django | 6.0.11 (was 6.1.4) | 6.1.4 | 🟡 Pinned for MySQL 8.0 compatibility — see §11 | Core framework (§29) |
| djangorestframework | 3.18.3 | 3.18.3 | 🟢 Current | REST API (§29) |
| django-cors-headers | 4.9.0 | 4.9.0 | 🟢 Current | SPA ↔ API CORS (§29) |
| python-dotenv | 1.2.4 | 1.2.4 | 🟢 Current | Environment configuration (§25) |
| asgiref | 3.13.0 | 3.13.0 | 🟢 Current (Django transitive) | ASGI/WSGI glue |
| sqlparse | 0.6.1 | 0.6.1 | 🟢 Current (Django transitive) | SQL formatting |
| tzdata | 2026.6 | 2026.6 | 🟢 Current (Django transitive) | UTC/timezone data (NFR-014) |

**Checks performed**

- `pip list` output exactly matches `requirements.txt` — no drift between declaration and environment.
- `pip check` → `No broken requirements found.`
- `manage.py check` → `System check identified no issues (0 silenced).`
- All 7 packages are at the latest published version; no upgrade is pending.

**Gaps in dependency hygiene**

- No `requirements-dev.txt` / `requirements-prod.txt` split, no hash pinning, no lock file.
- `pip-audit` / `safety` is not installed, so the Python tree has **no vulnerability scan** (npm has one; Python does not).
- No Python linter/formatter (`ruff`, `black`, `flake8`) or type checker (`mypy`, `django-stubs`) configured.
- No `pyproject.toml` / `setup.cfg`, so tool configuration has no home yet.

### 3.2 Required by the PRD but not installed

| Package / capability | PRD reference | Priority | Impact if absent |
|---|---|---|---|
| `psycopg[binary]` | §23, §25, §29 (PostgreSQL production default) | **P0** | Cannot run the recommended production database; `DATABASES` is hardcoded to SQLite |
| `mysqlclient` (or `PyMySQL`) | §23.5, §25, §29 (MySQL supported) | P1 | "Configurable SQLite/MySQL/PostgreSQL" requirement cannot be met |
| `stripe` | §6.8, §18, FR-025/026 | **P0** | Checkout, webhooks, portal, subscription reconciliation all blocked |
| `drf-spectacular` (or `drf-yasg`) | NFR-012 (API documentation), §24 | P1 | No OpenAPI schema / API docs |
| `gunicorn` or `uvicorn[standard]` | §25.1, §34 | **P0 (deploy)** | No production WSGI/ASGI server |
| `whitenoise` (or CDN config) | §34 (static assets) | P1 | Static files unserved in production |
| `sentry-sdk` | NFR-010, §29 (error tracking) | P1 | No exception visibility |
| `django-filter` | §16 (inbox filters), §24.5 | P1 | Filters must be hand-rolled |
| `django-ratelimit` or `django-axes` | NFR, §21 (public endpoint abuse controls) | P1 | DRF built-in throttles exist but have no shared-cache backing |
| `redis` + `django-redis` | §25.3/§25.4 (cache, throttle coordination, Celery broker) | P1 | Multi-instance rate limiting/caching unavailable; optional per PRD |
| `celery` | §25.1 (async email/retries), §20 | P2 (PRD allows deferral) | Background work must be synchronous |
| `Pillow` | §6.3, §23 (profile photo) | P1 | `ImageField` cannot be used |
| `django-storages[s3]` + `boto3` **or** `django-storages[azure]` + `azure-storage-blob` | §25.3, §29 (object storage) | P1 | Profile images would have to live on local disk |
| `django-anymail` (or provider SDK / SMTP) | §20, §29 (Postmark/SendGrid/SES) | **P0 for launch** | `MAILERS` uses the console backend; no real email is sent |
| `pytest`, `pytest-django`, `coverage`, `factory-boy` | §33 (testing strategy) | P1 | Only `django.test.TestCase` available; no coverage measurement |
| `playwright` / `cypress` (frontend e2e) | §33 (end-to-end tests) | P1 | No e2e harness |

**Not needed (already provided by installed packages):** session auth, password hashing, CSRF, pagination classes, throttling classes, email token generation (`PasswordResetTokenGenerator` subclass), and URL/field validation are all available in Django/DRF without new packages. Email *verification* does not strictly require `django-allauth`; a token-based flow can reuse Django primitives.

---

## 4. Frontend Dependencies

### 4.1 Installed (from `TestimonialSite.Frontend/package.json`)

| Package | Declared | Installed | Latest | Status |
|---|---|---|---|---|
| @angular/core, common, compiler, forms, platform-browser, router | ^22.3.0 | 22.3.2 | 22.3.2 | 🟢 Current |
| @angular/cli, @angular/build, @angular/compiler-cli | ^22.3.0 | 22.3.0 (build/cli), 22.3.2 (compiler-cli) | 22.3.0 | 🟢 Current; minor patch skew (see §7) |
| rxjs | ~7.8.0 | 7.8.2 | 7.8.2 | 🟢 Current |
| tslib | ^2.3.0 | 2.9.1 | 2.9.1 | 🟢 Current |
| typescript | ~6.0.2 | 6.0.3 | **7.0.2** | 🟡 Intentionally behind — required by Angular 22 (see §7) |
| vitest | ^5.0.0 | 5.1.2 | 5.1.2 | 🟢 Current |
| jsdom | ^31.0.0 | 31.0.1 | 31.0.1 | 🟢 Current |
| prettier | ^3.8.1 | 3.10.2 | 3.10.2 | 🟢 Current |

**Checks performed**

- `npm ls --depth=0` reports a clean tree (no `UNMET`/`INVALID` entries).
- `npm audit` → **0 vulnerabilities** across 453 packages (11 prod, 443 dev, 191 optional).
- Angular unit tests: `1` test file, `2` tests passed (Vitest 5.1.2, jsdom 31.0.1).
- No `zone.js` dependency — Angular 22 is zoneless by default, which is favorable for widget performance but constrains library choices.
- `package-lock.json` is committed; `node_modules/`, `dist/`, `.angular/` are gitignored.

### 4.2 Required by the PRD but not installed / configured

| Capability | PRD reference | Priority | Notes |
|---|---|---|---|
| HTTP client configuration | §24, all dashboard flows | **P0** | `provideHttpClient()` and a credentials/CSRF interceptor are missing; `@angular/forms` is installed but unused |
| Routing / app shell | §12 site map, §13 IA | **P0** | `routes` is empty; no dashboard, auth, spaces, inbox, widget, or billing routes |
| Charts library (`chart.js` + `ng2-charts`, or ECharts) | §15, FR-022 | P1 | No charting dependency; analytics is P0/P1 |
| UI component kit / design system (Angular Material, PrimeNG, Tailwind, or custom) | §32 UX/UI | P1 | No components; choice affects accessibility (WCAG 2.2 AA) effort |
| Drag-and-drop form builder (`@angular/cdk`) | §6.2/6.3 (form config) | P2 | Not required if form config stays a settings list |
| ESLint (`angular-eslint`) | NFR-012 | P1 | `ng lint` target absent; only Prettier is configured |
| E2E framework (Playwright/Cypress) | §33 | P1 | `ng e2e` is not configured |
| Standalone widget runtime build target | §17, §25.3 | **P0** | `angular.json` has a single browser app; no separate framework-free widget bundle/project |
| SSR/prerender (`@angular/ssr`) | NFR-002, NFR-015, §35 (SEO decision) | P2 | Public Space pages are SPA-only otherwise; SEO requirement needs an explicit decision |
| Environment configuration (`environment.ts` / runtime config) | §25, §34 | P1 | API base URL is not configurable; dev relies on CORS at `localhost:4200` |

**Important:** the PRD's widget must be framework-independent. Do **not** ship the widget as an Angular application; add a separate library/application build (Vite/esbuild or an Angular library with no runtime dependency) so the embed bundle does not carry Angular.

---

## 5. Stack-Area Readiness Matrix

*Updated 2026-12-07 after dependency resolution. Implementation status reflects code present in the working tree; "ready to configure" means the package and settings hook exist but external credentials or a service are still required.*

| PRD stack area | Dependencies present? | Implementation present? | Overall |
|---|---|---|---|
| Web framework (Django) | ✅ Django 6.0.11 | ✅ settings/project | 🟢 Ready |
| REST API (DRF) | ✅ DRF 3.18.3 + filtering, pagination, schema | ✅ 6 endpoints | 🟡 Scaffold only |
| Authentication (Django auth) | ✅ | 🟡 login/logout/register/me | 🟡 Missing verification/reset API |
| Relational DB (SQLite) | ✅ (stdlib) | ✅ dev/CI fallback | 🟢 Ready |
| Relational DB (PostgreSQL) | ✅ `psycopg[binary]` 3.3.9 + env config | ❌ no server available | 🟡 Ready to connect |
| Relational DB (MySQL) | ✅ `mysqlclient` 2.3.2 + env config | ✅ DB created, migrations/tests pass | 🟢 Ready |
| Sessions/CSRF/CORS | ✅ | ✅ | 🟢 Ready |
| Payments (Stripe) | ✅ `stripe` 17.1.0 + settings | ❌ no keys/endpoints yet | 🟡 Ready to implement |
| Transactional email | ✅ Django SMTP backend + env config | 🟡 console in dev; no provider account | 🟡 Ready to configure |
| Background tasks (Celery) | ✅ `celery` 5.7.0 + Redis config | 🟡 eager mode; no broker running | 🟡 Installed/configured |
| Cache / rate-limit coordination (Redis) | ✅ `redis` 8.2.0 + `django-redis` 7.0.0 | 🟡 LocMem fallback in use | 🟡 Ready; daemon absent |
| Object storage (S3/Azure) | ✅ `django-storages` + `boto3` + `Pillow` | 🟡 local filesystem default; S3 optional | 🟡 Ready to configure |
| Analytics/charting | ✅ `chart.js` 4.6.3 | ❌ no chart component yet | 🟡 Dependency resolved |
| Widget runtime | ✅ standalone TS bundle + `esbuild` 0.28.2 | ✅ v1 loader builds (2.4 KB) | 🟢 Ready (public API pending) |
| Observability (Sentry/OTel, structured logs) | ✅ `sentry-sdk` 3.0.2 + logging config | 🟡 no DSN; health endpoint present | 🟢 Ready to configure |
| CI/CD | ✅ `.github/workflows/ci.yml` | 🟡 defined, not yet run on GitHub | 🟡 Defined |
| API documentation | ✅ `drf-spectacular` 0.30.0 | ✅ `/api/schema/` + `/api/docs/` return 200 | 🟢 Ready |

---

## 6. PRD Coverage Snapshot

### 6.1 Functional requirements (FR-001 … FR-030)

| Status | Count | Requirements |
|---|---|---|
| ✅ Complete | 0 | — |
| 🟡 Partial | 2 | FR-001 (register exists, but username-based and unverified), FR-003 (sign-in/out exist; password reset only as Django HTML views, no API) |
| 🔴 Not started | 28 | All remaining FRs, including all **24 P0** requirements except the two partials |

Notable P0 blockers by dependency: FR-025/FR-026 (Stripe SDK), FR-024 (atomics require PostgreSQL/MySQL validation), FR-002 (email backend), FR-019/FR-020 (widget runtime), FR-021/FR-022 (dashboard/charting), FR-008/FR-009/FR-010/FR-011 (no domain models/modules).

### 6.2 API surface

PRD defines 38 endpoints across 7 groups. Implemented today: 3 PRD-mapped endpoints plus 3 scaffolding endpoints (health, CSRF, `me`):

| Implemented | PRD equivalent | Divergence |
|---|---|---|
| `GET /api/health/` | none | Extra scaffolding endpoint |
| `GET /api/auth/csrf/` | none | Extra SPA convenience endpoint |
| `POST /api/auth/register/` | `POST /api/v1/auth/register` | Requires `username`; email optional; no normalized-email uniqueness; auto-logs in (PRD expects verification) |
| `POST /api/auth/login/` | `POST /api/v1/auth/login` | Username-based, PRD specifies email + password |
| `POST /api/auth/logout/` | `POST /api/v1/auth/logout` | Path prefix differs |
| `GET /api/auth/me/` | none (implied) | Extra endpoint |

Missing: password reset API, email verification, workspace/dashboard, spaces, public collection, testimonials, widgets, billing/webhooks. No `/api/v1` prefix, no pagination defaults, no response envelopes, no correlation IDs.

### 6.3 Data model

| PRD entity | Status |
|---|---|
| Users | 🟡 Exists as `AbstractUser` pass-through: integer `id` (BigAutoField, not GUID), `username` login, no `NormalizedEmail`, no `EmailConfirmed` |
| Workspaces, WorkspaceMembers, Plans, Subscriptions | 🔴 Missing |
| Spaces, Testimonials | 🔴 Missing |
| Widgets, WidgetSpaces | 🔴 Missing |
| Files, StripeWebhookEvents, AuditLogs | 🔴 Missing |

**Time-sensitive:** PRD §21/§23 requires a custom user model with GUID PK and email identity. A custom model **is** correctly installed before the first migration (good), but its fields must be finalized and migrated **now**, while the only data is local/gitignored. Changing it after domain FKs and production data exist is exactly the migration pain the PRD warns about.

---

## 7. Configuration, Contract & Compatibility Findings

### 7.1 `manage.py check --deploy` (captured 2026-12-07)

```
ERRORS:
?: (mail.E001) MAILERS 'default' uses a development-only backend (console.EmailBackend)

WARNINGS:
security.W004  SECURE_HSTS_SECONDS not set
security.W008  SECURE_SSL_REDIRECT not True
security.W009  SECRET_KEY is short/insecure or prefixed 'django-insecure-'
security.W012  SESSION_COOKIE_SECURE not True
security.W016  CSRF_COOKIE_SECURE not True
security.W018  DEBUG is True
```

These are expected for a dev scaffold but mean **NFR-006/§21 are not met** and the app cannot be staged or deployed as-is.

### 7.2 Settings and environment findings

| Finding | Detail | PRD reference |
|---|---|---|
| Database engine hardcoded | `django.db.backends.sqlite3`, `NAME = BASE_DIR / 'db.sqlite3'` | §25 "must not require code changes when switching engines" |
| Environment variables incomplete | `.env.example` has only 5 vars; no DB, Stripe, email, Redis, Sentry, or storage vars | §18, §20, §25 |
| Email backend is console | `MAILERS.default.BACKEND = console.EmailBackend` | §20, FR-028 |
| Production settings not split | Single `settings.py`; no dev/staging/prod modules or settings package | §25, §34 |
| Secret key fallback committed | `django-insecure-...` default literal in settings | §21 |
| CORS/CSRF defaults are dev-only | `http://localhost:4200` | §34 |
| Session auth only | DRF `SessionAuthentication`; consistent with PRD's cookie guidance (no JWT dependency needed) | §21 |
| `AUTH_USER_MODEL` set correctly | `accounts.User` + migration `0001_initial` | §21 (satisfied) |
| `LOGIN_REDIRECT_URL = '/api/auth/me/'` | Redirects to a JSON endpoint; harmless but not a UI route | §6.1 |
| No `DEFAULT_AUTO_FIELD`/GUID strategy | Default integer PKs conflict with PRD GUID PKs | §23 |
| `MAILERS` (not `EMAIL_BACKEND`) | Correct for Django 6.x mail configuration; keep as is | — |

### 7.3 Version and compatibility risks

1. **Django 6.1 is a non-LTS release.** It is the latest on PyPI, but the next LTS is 6.2 (expected April 2027). For a greenfield SaaS, either accept the ~8-month bugfix window and plan the 6.2 LTS upgrade, or start on 5.2 LTS. Decide before launch; do not run an unsupported release in production.
2. **DRF 3.18.3 + Django 6.1.4** is functional here (checks and tests pass), but there is no CI matrix proving it across environments. Add one before relying on it.
3. **Angular patch skew:** `@angular/cli`/`@angular/build` are `22.3.0` while runtime packages are `22.3.2`. Harmless today, but run `npm dedupe`/align versions or `ng update` so CLI, builder, and compiler stay in lockstep.
4. **TypeScript 7.0.2 is the latest but must not be adopted yet.** The project correctly pins `~6.0.2`, which Angular 22 supports. Treat TS 7 as blocked until Angular's peer range allows it; Dependabot/Renovate must be configured to respect peer ranges, not "latest".
5. **Zoneless Angular 22:** no `zone.js`. Third-party UI/chart libraries must be zoneless-compatible (`provideZonelessChangeDetection` semantics); validate candidates before committing.
6. **SQLite cannot validate the PRD's concurrency rules** (atomic quota enforcement, webhook idempotency, transaction behavior). Business Rules 10/18 and §23.5 explicitly require the production engine for these tests; PostgreSQL must be in CI before quota/billing logic is accepted.
7. **Missing strict TypeScript:** `tsconfig.json` has no `strict: true` (nor `noUnusedLocals`/`noUnusedParameters`). Angular 22 CLI normally enables strict mode; its absence weakens NFR-012 maintainability. Add it now while the codebase is 9 files.
8. **No dependency automation/scanning:** no CI, no `pip-audit`, no Dependabot/Renovate. `npm audit` is clean today only because someone ran it manually.

---

## 8. Recommended Dependency Roadmap

### Phase 0 — Before writing domain models (this week)

1. **Freeze the user model contract:** UUID PK, email as login (`USERNAME_FIELD = 'email'`), `NormalizedEmail`/`EmailConfirmed`, unique email. Regenerate `0001_initial` while the local DB is disposable.
2. **Make the database configurable:** add `psycopg[binary]`, convert `DATABASES` to env-driven config (`DB_ENGINE`, `DB_NAME`, …), add `DATABASE_URL`-style parsing or explicit settings.
3. **Split settings:** `config/settings/base.py|dev.py|prod.py`; fail fast when `DJANGO_SECRET_KEY` is missing in prod; add `SECURE_*`/cookie flags.
4. **Add production/server deps:** `gunicorn` (or `uvicorn`), `whitenoise`, and a real email backend (SMTP now; provider SDK later).
5. **Add quality tooling:** `ruff`, `pytest`, `pytest-django`, `coverage`, `factory-boy`; `angular-eslint`; enable TS `strict`; add CI running Django tests, Angular tests/build, `npm audit`, and `pip-audit` on **SQLite + PostgreSQL**.
6. **Add `stripe`** and the Stripe env vars (secret key, webhook secret, price ID) so billing work is not blocked.
7. **Add `drf-spectacular`** and publish `/api/schema` early to lock the `/api/v1` contract.

### Phase 1 — P0 feature enablement

- `stripe` + webhook event table + idempotency (FR-025/026).
- Email verification/reset flow (built-in token generator; provider backend).
- `drf-spectacular`, `django-filter`, throttling with Redis (or a documented single-instance limitation).
- Frontend: `provideHttpClient` + CSRF/credentials interceptor, routing shell, auth guards, environment config.
- Widget: separate framework-free build target and a versioned public bundle (no Angular runtime).

### Phase 2 — P1 / growth enablers

- `chart.js` (+ wrapper) for analytics charts; UI kit decision (+ accessibility budget).
- `Pillow`, `django-storages`, `boto3` **or** Azure Blob SDK for profile photos.
- `celery` + `redis` for email retries, webhook reconciliation, cleanup jobs, usage-limit warnings.
- `sentry-sdk` + structured logging/correlation IDs; health/readiness endpoints.
- Playwright e2e; contract tests against the widget runtime.
- MySQL driver if the "configurable engine" promise is kept publicly; verify JSON/partial-index parity per §23.5.

### Suggested `requirements` layout

```
requirements/base.txt   Django, DRF, cors-headers, python-dotenv, psycopg[binary],
                        stripe, drf-spectacular, django-filter, Pillow
requirements/dev.txt    -r base.txt + pytest, pytest-django, coverage, factory-boy, ruff, pip-audit
requirements/prod.txt   -r base.txt + gunicorn, whitenoise, sentry-sdk, redis, django-redis,
                        celery, django-storages[...], boto3|azure-storage-blob, django-anymail
```

Keep exact pins in deployment artifacts and use ranges in development, so upgrades are deliberate rather than accidental.

---

## 9. Verification Evidence

| Check | Command | Result |
|---|---|---|
| Declared vs installed Python deps | `pip list` | Exact match with `requirements.txt` |
| Dependency integrity | `pip check` | No broken requirements |
| Django config | `manage.py check` | 0 issues |
| Deployment config | `manage.py check --deploy` | 1 error (`mail.E001`) + 6 security warnings |
| Backend tests | `manage.py test` | 3 tests, OK (6.98 s) |
| Frontend tree | `npm ls --depth=0` | 15 direct deps, no unmet/invalid |
| Frontend vulnerabilities | `npm audit --json` | 0 total (0 prod, 0 dev) |
| Frontend tests | `ng test --watch=false` | 1 file, 2 tests passed (2.83 s) |
| Latest versions | PyPI JSON API, npm registry | All installed packages current except TypeScript (intentionally) |

Not run (not available in the repo): `pip-audit`, `ruff`, coverage, e2e tests, PostgreSQL integration tests, production build re-verification (last verified in git history at `6b139c5`).

---

## 10. Assumptions & Limitations

- "Latest" versions reflect PyPI/npm registry state on **2026-12-07**; re-check before upgrading.
- Feature coverage was judged from repository contents, not from the PRD's intent. Scaffolding endpoints (health, CSRF, `me`) are counted as extra, not as PRD requirements.
- `db.sqlite3` was treated as disposable local state; the review assumes it is not production data (it is gitignored).
- No security/penetration testing was performed; the security section reflects framework checks and static configuration only.
- The PRD's open decisions (currency, tax, consent wording, deletion policy, SEO, email/hosting providers) remain unresolved; several of them change dependency choices (Stripe Tax, django-anymail provider, CDN/storage vendor).

---

## 11. Dependency Resolution Update — 2026-12-07 18:07 (+06:00)

### 11.1 MySQL verification, database creation, and framework pin

- Credentials were read from `docs/Credentials/locelhost_credential.md` (the file is gitignored). The secret is not reproduced here.
- Authenticated successfully against `127.0.0.1:3306` as `agentmysqluser`; server version **8.0.46** (MySQL Community Server).
- Confirmed the account has global `CREATE`, `DROP`, `ALTER`, `INDEX`, and `CREATE TEMPORARY TABLES` privileges, sufficient for migrations and Django test databases.
- Created the application database:

```sql
CREATE DATABASE IF NOT EXISTS testimonialsite_local
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

- **Framework pin:** Django 6.1.4 refuses MySQL < 8.4 (`NotSupportedError: MySQL 8.4 or later is required (found 8.0.46)`). To use the provided MySQL 8.0 server rather than upgrade a shared local instance, Django was pinned to **6.0.11**, whose MySQL backend supports **8.0.11+**. The email settings were switched from Django 6.1’s `MAILERS` to 6.0’s `EMAIL_*` settings accordingly.
- Upgrade path: move the server to MySQL 8.4 LTS (or 8.4-compatible managed MySQL) and then raise Django to 6.1+/6.2 LTS; revisit the email settings block at that point.

### 11.2 Packages installed

Backend runtime (`requirements.txt`):

| Package | Version | Purpose (matrix row) |
|---|---|---|
| Django | 6.0.11 | Web framework |
| djangorestframework | 3.18.3 | REST API |
| django-cors-headers | 4.9.0 | Sessions/CSRF/CORS |
| python-dotenv | 1.2.4 | Environment configuration |
| mysqlclient | 2.3.2 | MySQL driver |
| psycopg[binary] | 3.3.9 | PostgreSQL driver |
| drf-spectacular | 0.30.0 | API documentation |
| django-filter | 26.2 | API filtering |
| stripe | 17.1.0 | Payments |
| celery | 5.7.0 | Background tasks |
| redis | 8.2.0 | Cache/broker client |
| django-redis | 7.0.0 | Django cache backend |
| Pillow | 13.0.0 | Image handling |
| django-storages | 1.14.6 | Object storage |
| boto3 | 1.44.19 | S3 storage driver |
| sentry-sdk | 3.0.2 | Error tracking |
| gunicorn | 27.0.1 | Production WSGI server |
| whitenoise | 6.12.0 | Production static files |

Development tooling (`requirements-dev.txt`): `pytest` 9.2.0, `pytest-django` 4.14.0, `coverage` 7.18.0, `factory-boy` 3.3.3, `ruff` 0.17.6, `pip-audit` 2.10.1. A full resolved snapshot is stored in `requirements.lock.txt` (83 packages).

Frontend: `chart.js` 4.6.3 (analytics) and `esbuild` 0.28.2 (widget bundle) added; 17 direct dependencies total, `npm audit` still reports **0 vulnerabilities**.

### 11.3 Configuration and code changes

| File | Change |
|---|---|
| `TestimonialSite.Api/config/settings.py` | Env-driven `DB_ENGINE` (`sqlite` / `mysql` / `postgresql`); MySQL `utf8mb4` + `STRICT_TRANS_TABLES` + `read committed`; `django_filters`, `drf_spectacular`; pagination, filtering, throttling, schema class; Redis cache with LocMem fallback; Celery settings; SMTP email settings; Stripe keys; S3 storage switch; Sentry init; structured logging; production security flags gated by `DEBUG`; WhiteNoise only when `DEBUG=False` |
| `TestimonialSite.Api/config/celery.py`, `config/__init__.py` | Celery application + Django auto-discovery |
| `TestimonialSite.Api/config/urls.py` | `/api/schema/` and `/api/docs/` (OpenAPI 3 + Swagger UI) |
| `TestimonialSite.Api/accounts/serializers.py`, `accounts/views.py` | Schema annotations/serializers so OpenAPI generation has zero warnings |
| `TestimonialSite.Api/requirements.txt`, `requirements-dev.txt`, `requirements.lock.txt` | Runtime/dev split, exact pins, full lock |
| `TestimonialSite.Api/pyproject.toml` | Ruff (py312, E/F/I/UP/B/DJ) and pytest-django configuration |
| `TestimonialSite.Api/.env` (gitignored), `.env.example` | DB/Stripe/email/Redis/S3/Sentry variables |
| `TestimonialSite.Frontend/package.json`, `tsconfig.widget.json`, `widgets/src/index.ts` | Framework-free widget runtime + `build:widget` / `typecheck:widget` scripts |
| `.github/workflows/ci.yml` | Backend (MySQL 8.0 service + SQLite) and frontend jobs: install, lint, audit, migrate, test, build, schema validation |
| `.gitignore` | Ignores widget build output |

### 11.4 Verification evidence

| Check | Command | Result |
|---|---|---|
| MySQL connection | `mysql -e "SELECT @@version"` | `8.0.46` |
| Database created | `information_schema.SCHEMATA` query | `testimonialsite_local`, `utf8mb4`, `utf8mb4_unicode_ci` |
| Django uses MySQL | `manage.py shell -c "...connection.vendor..."` | `mysql`, `testimonialsite_local`, server `(8, 0, 46)` |
| Migrations | `manage.py migrate --noinput` | All `accounts`, `admin`, `auth`, `contenttypes`, `sessions` migrations applied |
| Tables | `information_schema.TABLES` | 10 tables, all `InnoDB` / `utf8mb4_unicode_ci` |
| Backend tests (MySQL) | `manage.py test` | `Ran 3 tests ... OK` (3.57 s), test DB `test_testimonialsite_local` created/destroyed |
| Backend tests (SQLite) | `manage.py test` with `DB_ENGINE=sqlite` | `Ran 3 tests ... OK` |
| Pytest | `pytest -q` | `3 passed in 5.47s` |
| System check | `manage.py check` | 0 issues |
| Deploy check | `manage.py check --deploy` (DEBUG=False, strong secret, SMTP) | **0 issues** (was 1 error + 6 warnings) |
| Lint | `ruff check .` | `All checks passed!` |
| Python audit | `pip-audit -r requirements.txt` | `No known vulnerabilities found` |
| Dependency integrity | `pip check` | `No broken requirements found.` |
| OpenAPI | `manage.py spectacular --file schema.yml --validate` | `OK` (0 warnings/errors) |
| Docs endpoints | `GET /api/schema/`, `/api/docs/` via test client | `200 application/vnd.oai.openapi`, `200 text/html` |
| Celery wiring | import `config.celery` | app `testimonialhub`, broker `redis://localhost:6379/0`, `eager=True` |
| Stripe/storage/Sentry imports | runtime import check | `stripe 17.1.0`, `S3Storage`, `sentry-sdk 3.0.2` |
| Widget type-check | `npm run typecheck:widget` | Passed |
| Widget build | `npm run build:widget` | `widgets/dist/widget.v1.js` — 2,482 bytes |
| Angular build | `npm run build` | Success — 219.17 kB initial bundle |
| Frontend audit | `npm audit` | 0 vulnerabilities |
| Secret hygiene | `git check-ignore -v` | `.env` and `docs/Credentials/locelhost_credential.md` are ignored |

### 11.5 External prerequisites still outstanding

These do not block dependency resolution, but the corresponding features cannot run end-to-end until they are supplied:

1. **Redis** is not installed as a service on this machine. Cache falls back to per-process `LocMemCache` and Celery runs eagerly; start Redis (or set `REDIS_URL` to a hosted instance) to use shared throttling/cache and real async tasks.
2. **Stripe** test secret key, publishable key, price ID, and webhook signing secret must be placed in `.env`.
3. **Email** provider credentials/verified sender domain are required; the development console backend intentionally prints messages instead of sending them.
4. **Object storage** bucket and credentials are needed only when profile-photo uploads begin; local filesystem storage is the default.
5. **PostgreSQL** has its driver and settings branch but no local server was available to execute an integration test.
6. **Sentry DSN** is blank; logging is active, but error reporting stays disabled until configured.
7. **CI** workflow is defined but has not executed on GitHub; the same commands were run locally.
8. **Product implementation** (spaces, testimonials, widgets API, billing endpoints, frontend screens) remains outstanding per §6; this update resolves the dependency layer only.

