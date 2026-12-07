# Keys checklist

Which external keys Temveris reads, what happens when each one is missing, and
what to set before going live. Put every value in the one repo-root `.env`
(git-ignored) or the host's secret store, never in git. `.env.example` at the
repo root lists every name, grouped by feature.

"Verified" means it was checked on the local stack (`local.ini`) with no
external keys set and outbound traffic blocked by a dead proxy. No external
service was contacted.

## Required: the app does not start without these

| Variable | Used for |
|---|---|
| `DATABASE_URL` | PostgreSQL connection. Locally: `temveris_local` on `127.0.0.1:5433` (see `local.ini`). |
| `SECRET_KEY` | Signs access tokens. Also the fallback signing key for unsubscribe links. Use a long random value. |

## Optional: the app runs without these

| Key(s) | Feature | Without it (verified locally) | Set before going live? |
|---|---|---|---|
| `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET` (with `BILLING_PROVIDER=stripe`) | Card payments, customer portal, Stripe webhooks | `BILLING_PROVIDER=stub`: checkout returns a stub session (200). `/api/admin/billing/webhook` returns 400 "Webhook secret is not configured". `/api/v1/billing/webhooks/stripe` returns 200 `received:false, verified:false`, so nothing is processed. Customer portal returns 400 "No Stripe customer linked". | Yes, to take payments. Leave `TEMVERIS_ALLOW_UNVERIFIED_WEBHOOKS` unset in every environment except tests. |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_ANON_KEY`, `SUPABASE_SCREENSHOTS_BUCKET` (with `STORAGE_BACKEND=supabase`) | Screenshot storage; desktop installer downloads | `STORAGE_BACKEND=local` stores screenshots under `tracker-data/uploads/`. Upload and admin viewing both work (fixed in Part F, see below). `/desktop/latest` returns 503 "SUPABASE_URL is not configured on the backend". | Yes, for multi-instance hosting: local disk is not shared between servers. Create the bucket **private**. |
| `RESEND_API_KEY` or `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`; `FROM_EMAIL`, `ADMIN_EMAIL`, `HR_EMAIL`, `EMAIL_SENDER_DOMAIN`, `EMAIL_LOGO_URL` | Invites, password-reset codes, verification, trial and dunning emails | No email is delivered (`DISABLE_EMAILS=1` locally). `/api/email-health` reports `resend_configured:false, smtp_configured:false`. Forgot-password still answers "OTP has been sent". That reply is optimistic by design, and the real delivery state goes to the audit log. Locally, reset a password with `create_admin.py` instead. | Yes. Without email, invited users cannot set a password and nobody can reset one. |
| `ANTHROPIC_API_KEY`, `TEMVERIS_AI_MODEL` | KAIROS assistant, AI summaries | KAIROS chat answers from its built-in help content (200). Worker help returns "Kairos isn't available in this workspace yet." AI summary returns the computed numbers without generated text (200). | Optional. Sends workspace text to a third party, so it needs an owner decision. |
| `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET` | "Sign in with Google" | `/auth/google/start` and `/auth/google/login` redirect to `/sso/callback?provider=google&error=not-configured`. Email and password login is unaffected. | Optional. |
| `SIGNUP_CHALLENGE_SECRET`, `SIGNUP_CHALLENGE_REQUIRED` | Bot check on public signup | Not set: the check is skipped and signup works without it (`app/commercial/challenge.py`). | Yes, if public signup is open. |
| `UNSUBSCRIBE_SECRET`, `UNSUBSCRIBE_URL_BASE` | Signed one-click unsubscribe links | Falls back to `SECRET_KEY`. A bad token is refused (4xx). | Recommended, so links survive a `SECRET_KEY` rotation. |
| `TEMVERIS_ALERT_WEBHOOK_URL`, `TEMVERIS_ALERT_OPS_EMAILS` | Ops alerts to Slack-style webhooks | Alerts are not posted anywhere. | Recommended. |
| `KAIROS_DATABASE_URL` | Separate database for KAIROS | Uses `DATABASE_URL`. | Optional. |
| `APP_DOWNLOAD_URL` | "Download App" link target | `/download/app` returns 404. No installer is linked. | Yes, once an installer is published. |

## Local-only switches (never in production)

`DISABLE_EMAILS=1`, `BILLING_PROVIDER=stub`, `CRM_PROVIDER=stub`,
`BILLING_JOBS_DISABLED=1`, `COOKIE_SECURE=0`, `STORAGE_BACKEND=local`.

## Fixed in Part F

- **Local-mode screenshots could not be viewed.** `GET /api/screenshots/{id}/image`
  looked one folder above the one the uploader writes to, so every
  local-storage image returned 404. Since fix 1.4 this endpoint is the only
  way to an image. It now reads from the uploader's `UPLOAD_DIR`. Test:
  `tests/test_screenshot_access_1_4.py::test_local_storage_image_is_served`.

## Not verified

- Behaviour **with** real keys: Stripe, Supabase, Resend, SMTP, Anthropic and
  Google were never contacted. That is out of scope for local work.
