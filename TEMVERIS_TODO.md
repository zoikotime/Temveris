# Temveris — placeholders and open items

The rebrand is done in code, but several values are **placeholders**
because no real Temveris domain, mailbox or artwork exists yet. Replace each one
before any public deployment, then delete its row.

## 1. Placeholders to replace

`temveris.example` is a reserved, non-resolving domain. Search the repo for
`temveris.example` to find every use.

| Placeholder | Where it is used | Replace with |
|---|---|---|
| `https://app.temveris.example` (web app origin) | `VITE_PUBLIC_ORIGIN` default (`frontend/src/config.js`, `frontend/src/lib/supabase.js`, `.env.example`); desktop `WEBSITE_URL` default (`desktop-tracker/main.js`, override with env `TEMVERIS_URL`); `UNSUBSCRIBE_URL_BASE` and `EMAIL_LOGO_URL` defaults (`backend/app/notifications/suppression.py`, `backend/app/email_service.py`); desktop `homepage`; canonical/og/twitter URLs in `frontend/index.html`; Kairos `customer_application` / `campaign_redirect_domain` | Real app URL |
| `https://temveris.example` (+ `/start`, `/contact`, `/pricing`) | Kairos knowledge base (`marketing_site`, signup and contact links), comments | Real marketing site |
| `https://api.temveris.example` | Kairos `api_surface`; browser-extension popup placeholder; comment in `backend/main.py` | Real API URL |
| `https://admin.temveris.example`, `https://status.temveris.example` | Kairos knowledge base | Real URLs, or remove |
| `https://docs.temveris.example/security/recovery` | "View recovery policy" button, `frontend/src/components/workspace/SecurityCenter.jsx` | Real docs page |
| `https://updates.temveris.example/${os}/` | Electron auto-update feed, `desktop-tracker/package.json` → `build.publish.url` | Real update host (bucket/CDN) |
| `https://updates.temveris.example/{win,mac,linux}/…` | Installer downloads: `DESKTOP_DOWNLOADS` in `frontend/src/config.js`; `APP_DOWNLOAD_URL` default in `backend/app/email_service.py` | Real installer URLs |
| Workspace suffix `temveris.example` | `VITE_WORKSPACE_DOMAIN_SUFFIX` default (`frontend/src/config.js`) | Real workspace domain |
| `support@`, `info@temveris.example` | Sender/reply defaults (`SMTP_USER`, `FROM_EMAIL`, `ADMIN_EMAIL` in `backend/app/email_service.py`), mail footers, frontend support links (VerifyOtp, WorkspaceActivation, OrganizationSetup, Unsubscribe, install guides, Kairos), desktop `author`/`maintainer`, Kairos contacts | Real mailboxes |
| Sender identity domain `temveris.example` | `EMAIL_SENDER_DOMAIN` default (`backend/app/notifications/classification.py`) → approvals@, billing@, security@ … ; email `Message-ID` domain | Real sending domain (with SPF/DKIM) |
| `admin@temveris.example`, `admin3@temveris.example` | Admin dashboard initial state; `backend/create_admin.py` `TENANT_EMAIL`; `SUPER_EMAIL` is `info@temveris.example` | Real admin addresses |
| `@temveris` | Twitter/X handle in `frontend/index.html` | Real handle |
| Company / legal name `Temveris` | Desktop `author`, `copyright`, `maintainer`; `<meta name="author">`; Kairos `_meta.owner`; "Temveris Leave Policy" (`LeavePage.jsx`, `backend/app/leave/router.py`) | Legal entity name |
| Placeholder logo set | `frontend/src/assets/Temveris_*`, `frontend/public/favicon.{svg,jpg}` (also og:image), `backend/app/email_assets/temveris_logo.png`, `desktop-tracker/assets/icon.{png,ico,icns}` + `icons/NxN.png`, `browser-extension/icons/*` | Drop real masters into `./brand/` and run `backend/venv/Scripts/python brand/build_assets.py` (see `brand/README.md`) |

## 2. Not changed on purpose (needs a decision or a later phase)

- **Brand colours** are still the old palette (`frontend/tailwind.config.js`, `BRAND` in `backend/app/email_service.py`). Supply `./brand/colors.txt` to change them.
- **`frontend/src/assets/login-hero.jpg`** still shows the previous product's wordmark inside the picture. It needs new artwork.
- **Internal keys kept for a later phase:** `tv_*` localStorage keys, `tv_refresh` cookie and `TEMVERIS_*` env names. Every other inherited identifier (logger names, CSS classes, the desktop bridge, the billing DOM event, an enum value, the Kairos intent id and two env names) was renamed to Temveris in Phase 7A: the desktop dev script now reads `TEMVERIS_URL`, the AI summary `TEMVERIS_AI_MODEL`.
- **Deploy workflows**: the Cloud Run `deploy.yml` / `deploy-dev.yml` were removed (they failed on every push). The remaining workflows (`ci.yml`, `release-desktop.yml`) are templates: each starts with a `# TEMPLATE` comment, and the Supabase project ref and updates bucket are `YOUR_*` placeholders. Fill them in and set the repo secrets before relying on them. `desktop-tracker/RELEASE.md` uses the same placeholders.
- **Kairos facts not rewritten** (pricing, 30-day trial, office addresses, response-time targets): review `backend/app/kairos/data/knowledge.json`. The billing code uses a 14-day trial.
- **Docs:** `docs/` and `runbooks/` now use the Temveris name in prose, but their content (audits, plans, playbooks) still describes the inherited codebase; review before sharing. The phase reports and `memory/` notes were deleted.
- **Alembic migrations** are scrubbed of real personal data. Migration `b6a3d9e52f14` marks organization id 1 as `billing_type='internal'` (free); on a fresh, empty database this matches nothing, but on a copy of the old database org 1 would stay unbilled.
- **Migrations need PostgreSQL.** `alembic upgrade heads` builds an empty Postgres database in one pass; baseline revision `59ff7a84d696` creates the 17 tables and 2 columns that only app startup used to create. The chain cannot run on SQLite, because many migrations use Postgres-only SQL (`DO $$` blocks, `SERIAL`, `now()`); the tests create their SQLite tables from the models instead.

## 3. Local history branches: never push

The local branches `main` (the old local one), `phase1-cleanup`, `phase2-rename`, `phase3-logo` and `phase4-local` hold the previous product's full history. Never push them, never use `git push --all` or `--mirror` in that clone, and do not branch from them. `origin/main` has the clean one-commit history; start new work from it.

## 4. OWNER DECISIONS

Decisions the owner made for Phase 7, with where each is implemented. A value
marked *configurable* can be changed per tenant without a code change.

- **Proof-of-work (POW) module: removed entirely** (task 1.2): routes, models, and the `work_records` and `fraud_events` tables (migration `6fd9e3af1e44`).
- **Screenshot reviewers** (task 1.5): admin and HR see every worker in their organization; a manager sees the workers whose `User.team` matches, trimmed and case-insensitive, a team in the same organization that the manager heads; everyone else sees only their own. Only admin or HR may change `User.team`. A site model and explicit manager assignment are not built (open F02 gap in `docs/RECONCILIATION_REGISTER.md`).
- **Screenshot deletion: admin only, audited** (task 1.5). Default chosen in Phase 7; confirm or widen to HR.
- **Desktop start at login: worker's choice, off by default** (task 1.8): a tray checkbox saved on the device (`prefs.json` in the app's user-data folder). The hidden, forced login item is gone, and each start removes it unless the worker opted in.
