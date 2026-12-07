# Setup

How to run the app locally, and which accounts a production deployment needs.

Commands are for a Unix-style shell; Windows differences are noted inline.
Local ports: backend **8010**, frontend **5180**, PostgreSQL **5433** (host side).
They avoid 8000, 5173 and 5432, which other local apps often hold. To use other
ports, change them consistently in `.env` and the start commands.

## Requirements

- Python 3.12
- Node.js 20.19 or later (22.12 or later also works)
- Docker (only for the local PostgreSQL)

## 1. Start PostgreSQL in Docker

```sh
docker run -d --name temveris-pg -e POSTGRES_USER=temveris -e POSTGRES_PASSWORD=<local-password> -e POSTGRES_DB=temveris_local -p 127.0.0.1:5433:5432 postgres:16-alpine
```

`127.0.0.1:5433` makes the database reachable from this machine only.

If a `temveris-pg` container already exists, start it (`docker start
temveris-pg`) and create the database inside it instead:

```sh
docker exec temveris-pg createdb -U temveris temveris_local
```

Stop and start it with `docker stop temveris-pg` and `docker start temveris-pg`.
`docker rm -f -v temveris-pg` deletes the container and its data.

## 2. Backend

### One `.env` for everything

All settings, for the backend, the web app and the desktop app's scripts, live
in one file at the repository root:

```sh
cp .env.example .env            # Windows: copy .env.example .env
```

`.env.example` lists every setting with a short note. For local work, `.env`
needs only:

```ini
DATABASE_URL=postgresql://temveris:<local-password>@127.0.0.1:5433/temveris_local
SECRET_KEY=<random string>
APP_ENV=development
FRONTEND_URL=http://localhost:5180
BACKEND_URL=http://localhost:8010
CORS_ALLOW_ORIGINS=http://localhost:5180
COOKIE_SECURE=0
STORAGE_BACKEND=local
DISABLE_EMAILS=1
SUPER_ADMIN_EMAILS=<your email address>
BILLING_PROVIDER=stub
CRM_PROVIDER=stub
BILLING_JOBS_DISABLED=1

VITE_API_URL=http://localhost:8010
VITE_PUBLIC_ORIGIN=http://localhost:5180
VITE_DEV_API_TARGET=http://127.0.0.1:8010
```

`.env` is git-ignored: real keys never go to GitHub. Only `.env.example`, with
no values, is committed. Only `VITE_*` names are built into the browser bundle,
so never give a secret a `VITE_` name.

### Install

From `backend/`:

```sh
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Create `SECRET_KEY` with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
`SUPER_ADMIN_EMAILS` is the address of the platform (super-admin) account you
create in step 4, for example `admin@temveris.example`.

With these values, emails are printed to the backend console instead of being
sent, and files are stored on local disk. Stripe is not configured, so upgrades
and payment-card changes on the Billing page fail locally. When you connect a
real service, add the settings listed for it in section 5.

`.env` is git-ignored. Never commit it.

### Migrations

```sh
alembic upgrade heads
```

Run it from `backend/` with the virtual environment active. It reads
`DATABASE_URL` from `.env` and builds the whole schema in an empty
database. Run it again after pulling new migrations. Migrations need
PostgreSQL; they do not run on SQLite.

### Start the backend

```sh
uvicorn main:app --reload --host 127.0.0.1 --port 8010
```

Check `http://127.0.0.1:8010/health`. The API reference is at
`http://127.0.0.1:8010/docs`.

To run fully offline, so that nothing the app calls on its own (public holiday
lists, translation) leaves the machine, start it with a dead proxy:
`HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9 NO_PROXY=localhost,127.0.0.1`
(PowerShell: set each with `$env:NAME="value"` first).

The backend serves the built web app only from `backend/static/`, which the
Docker image fills from `frontend/dist`. Locally, use the Vite dev server below.

## 3. Frontend

From `frontend/`:

```sh
npm ci
```

The web app reads the `VITE_*` lines of the root `.env` (section 2). Leave
`VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` empty: they serve a Google sign-in flow that the
current login page does not offer. An empty Turnstile key hides the signup
challenge.

Start the dev server (the port must be given: Vite's default 5173 is often
taken, and the backend only allows the origin in `CORS_ALLOW_ORIGINS`):

```sh
npm run dev -- --host 127.0.0.1 --port 5180 --strictPort
```

Open `http://localhost:5180`. If the backend runs on another address, change
`VITE_API_URL` and `VITE_DEV_API_TARGET` to that address (the dev server
forwards `/ws` and other relative paths there), and update `BACKEND_URL` in
`.env`.

## 4. Create the first admin

1. Put your email address in `SUPER_ADMIN_EMAILS` in `.env`.
2. From `backend/`, with the virtual environment active, run:

   ```sh
   python create_admin.py --super-admin
   ```

   It asks for a password (or reads `CREATE_ADMIN_SUPER_PASSWORD`) and creates
   a platform account for the first address in `SUPER_ADMIN_EMAILS`. The
   account has no tenant role until its first login promotes it.
3. Start or restart the backend, then log in at `http://localhost:5180` with
   that email address and password. The account becomes super admin on first
   login and opens `/super-admin`.
4. In the super-admin console, open **Create New Organization**. Enter the
   organization name, choose a **Timezone** (required, although the form does
   not mark it), and enter the email address of the organization's admin. Use
   an address other than your super-admin address, which already has an
   account. The result shows an invite link (`/set-password/...`). With
   `DISABLE_EMAILS=1` no email is sent, so open the link yourself to set that
   admin's password.

`python create_admin.py` without `--super-admin` creates a tenant admin
(`admin3@temveris.example`, password from `CREATE_ADMIN_TENANT_PASSWORD`) in the
first organization. It refuses when no organization exists yet.

### Demo data (optional, local only)

```sh
python scripts/seed_local_demo.py
```

It refuses to run unless `DATABASE_URL` points at `localhost` or `127.0.0.1`.
It creates "Demo Organization" with a tenant admin, HR, manager, finance user
and five workers (`demo.*@temveris.example`, password `Demo#Local2026` or
`SEED_DEMO_PASSWORD`), two teams, a work pattern, 14 days of clock sessions and
breaks, leave requests, holidays and correction requests. It creates no
screenshots or activity history. Running it again changes nothing.

## 5. Production accounts

| Account | Used for | Settings |
|---|---|---|
| Managed PostgreSQL 16 | Main database | `DATABASE_URL` |
| Supabase project (Storage) | Screenshots, leave attachments, organization logos | `STORAGE_BACKEND=supabase`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`. Create the three buckets yourself (the app does not): `SUPABASE_SCREENSHOTS_BUCKET` (default `screenshots`, private: the app serves screenshots only through its authenticated image endpoint), `SUPABASE_ATTACHMENTS_BUCKET` (default `leave-attachments`, private), `SUPABASE_ORG_BUCKET` (default `org-logos`, public). |
| Email provider: Resend, or any SMTP server | Invites, password resets, notifications | `RESEND_API_KEY` or `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`; `FROM_EMAIL`, `ADMIN_EMAIL`, `EMAIL_SENDER_DOMAIN`, `EMAIL_LOGO_URL`, `UNSUBSCRIBE_URL_BASE` (public URL of the backend). Add SPF and DKIM records for the sending domain, and do not set `DISABLE_EMAILS`. |
| Google Cloud OAuth client (Web application) | Google sign-in. Optional: the current login page has no Google button; the backend flow starts at `<BACKEND_URL>/auth/google/login`. | `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`; authorised redirect URI `<BACKEND_URL>/auth/google/callback` |
| Stripe | Subscriptions and invoices | `STRIPE_MODE=live`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET` (webhook endpoint `<BACKEND_URL>/api/admin/billing/webhook`), and one price ID per plan and cycle: `STRIPE_PRICE_VERIFIED_MONTHLY`, `STRIPE_PRICE_VERIFIED_ANNUAL`, `STRIPE_PRICE_GOVERNED_MONTHLY`, `STRIPE_PRICE_GOVERNED_ANNUAL`, `STRIPE_PRICE_SOVEREIGN_MONTHLY`, `STRIPE_PRICE_SOVEREIGN_ANNUAL` |
| Cloudflare Turnstile | Bot check on public signup | `SIGNUP_CHALLENGE_SECRET` (backend) and `VITE_TURNSTILE_SITE_KEY` (frontend build). Set both together. |
| Hosting: Google Cloud project with Cloud Run and Artifact Registry, plus a domain | Running the app | `APP_ENV=production`, `SECRET_KEY` (long random value; keep it stable), `FRONTEND_URL`, `BACKEND_URL`, `CORS_ALLOW_ORIGINS` (exact frontend origin), `COOKIE_SECURE=1`, `SUPER_ADMIN_EMAILS` |

Hosting notes:

- The root `Dockerfile` builds one image: the backend serves the built frontend
  and listens on port 8080. On start, `backend/start.sh` runs
  `alembic upgrade heads` and then starts gunicorn, even if the migration fails.
- `VITE_*` values are fixed when the frontend is built, so pass them as Docker
  build arguments. The `Dockerfile` currently accepts only
  `VITE_TURNSTILE_SITE_KEY`.
- `.github/workflows/deploy.yml` (runs on every push to `main`) and
  `deploy-dev.yml` (every push to `develop`) are Cloud Run templates. Until
  they are filled in, disable GitHub Actions for the repository or expect those
  runs to fail. To fill them in, replace their `YOUR_*` placeholders, add the
  repository secrets they reference, and change the values `deploy.yml`
  hard-codes: `STRIPE_MODE=test`, `CORS_ALLOW_ORIGINS=*` (the backend treats
  `*` as unset and only allows localhost) and no `COOKIE_SECURE`.
- `deploy-dev.yml` builds `Dockerfile.slim`, which does not run migrations.
  Run `alembic upgrade heads` against that database yourself.
- Desktop installers and auto-updates need a public download host as well; see
  `TEMVERIS_TODO.md`.
- The order in which to add real accounts and keys is in `docs/KEYS_CHECKLIST.md`.
- In production, billing jobs run by default; do not set `BILLING_JOBS_DISABLED`.
