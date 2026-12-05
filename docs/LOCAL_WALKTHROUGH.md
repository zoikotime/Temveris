# Local walkthrough

What was checked on the local stack, role by role, from login to logout.
Run it yourself with `docs/SETUP.md`. Every local value (database, ports,
throwaway logins) is in `local.ini` at the repo root.

- Backend: http://localhost:8010 (API docs at `/docs`)
- Frontend: http://localhost:5180. Open it as `localhost`, not `127.0.0.1`:
  CORS allows only `http://localhost:5180`.
- Database: `temveris_local` in the `temveris-pg` container (127.0.0.1:5433),
  built with `alembic upgrade heads`, then `backend/scripts/seed_local_demo.py`.

Checked 2026-12-05 with no external keys and outbound traffic blocked by a
dead proxy (see `docs/KEYS_CHECKLIST.md`).

## Logins (local only, throwaway)

| Role | Email | Password |
|---|---|---|
| Super admin (platform) | `admin@temveris.example` | `Super#Local2026` |
| Tenant admin | `demo.admin@temveris.example` | `Demo#Local2026` |
| HR | `demo.hr@temveris.example` | `Demo#Local2026` |
| Manager (heads Demo Team A) | `demo.manager@temveris.example` | `Demo#Local2026` |
| Finance (`payroll_finance_admin`) | `demo.finance@temveris.example` | `Demo#Local2026` |
| Workers | `demo.worker1` … `demo.worker5@temveris.example` | `Demo#Local2026` |

`create_admin.py` also creates `admin3@temveris.example` / `Tenant#Local2026`.

## Screens by role

| Role | Lands on | Menu |
|---|---|---|
| Super admin | `/super-admin` | Organizations, Trial & Signup Pipeline, Audit Trail, Billing & Subscriptions, Create New Organization |
| Tenant admin | `/admin` | Overview, Team Directory, Screenshots, Attendance & Timesheets, Reporting, Offboarding, Activity Log, Leave Management, Leave Summary, Public Holidays, Payroll Calculator (locked on this plan), Billing, Workspace Settings; plus "Open My Dashboard" |
| HR | `/admin` | Same as tenant admin |
| Manager | `/dashboard` | Same as worker (see findings) |
| Finance | `/dashboard` | Same as worker (see findings) |
| Worker | `/dashboard` | Today, My Schedule, Activity Log, Screenshots, My Timesheet, Leave & Requests, Public Holidays, My Pay (Estimate, Payslips), Daily Summary, My Data (What's Recorded, Who Viewed My Data, Privacy Controls, Corrections & Disputes, My Data Export), Profile, Notifications, Help, Settings, Sign Out |

Screenshots: `docs/walkthrough/01-login.jpeg`, `02-admin-dashboard.jpeg`,
`03-employee-dashboard.jpeg`, `04-super-admin.jpeg`.

## Every parameter-free GET, per role

234 GET routes with no path parameters were called with each role's token.

| Role | 200 | 403 | 422 | 401 | 400 / 404 | 5xx |
|---|---|---|---|---|---|---|
| Super admin | 131 | 69 | 26 | 3 | 4 | 1 |
| Tenant admin | 183 | 19 | 26 | 3 | 2 | 1 |
| HR | 170 | 32 | 26 | 3 | 2 | 1 |
| Manager | 91 | 112 | 25 | 3 | 2 | 1 |
| Finance | 89 | 114 | 25 | 3 | 2 | 1 |
| Worker | 89 | 114 | 25 | 3 | 2 | 1 |

Every non-200 response is expected:
- 403: role checks.
- 422: a required query parameter was missing.
- 401: the three former-worker routes take their own token.
- 400: `/api/v1/activation/status` needs a parameter.
- 404: `/download/app`, because no installer is published.
- 5xx: the only one is `/desktop/latest`, a 503 "SUPABASE_URL is not configured", which is the intended no-key answer.

No response body contained "zoiko".

## Flows, login to logout

Run through the API on a freshly rebuilt `temveris_local`. The desktop steps
send a Temveris desktop User-Agent, as the agent does.

| Step | Who | Result |
|---|---|---|
| Login, every role | all six | PASS |
| Wrong password refused | worker | PASS (401) |
| Clock in (desktop client) | worker | PASS |
| Start break, resume work | worker | PASS |
| Clock out | worker | PASS |
| Manual time with a reason | admin | PASS (30m added, reason kept) |
| Timesheet view | worker | PASS |
| Leave request | worker | PASS (flagged for HR review) |
| Leave approval | HR | PASS |
| Leave balance | worker | PASS |
| Correction request | worker | PASS (201) |
| Holidays | worker | PASS |
| Settings | admin | PASS |
| Reports | admin | PASS. The worker is refused (403) |
| Audit log | admin | PASS |
| Billing (stub provider) | admin | PASS |
| Screenshot upload, then admin view (local storage) | worker, admin | PASS, `Cache-Control: private, no-store` (fixed in Part F) |
| Profile | worker | PASS |
| Forgot password | anyone | PASS (200). No email is sent locally, see finding 4 |
| Logout | worker | PASS |

The UI was checked in Chrome for the login page, the admin, HR, manager,
finance and worker dashboards, and the super-admin console.

## REMOVED OR DENIED IN PHASE 7

These are absent on purpose. Do not report them as missing.

- **Proof-of-work module:** removed (fix 1.2).
- **Timelapse video:** removed (fix 1.3).
- **Public screenshot URLs:** removed (fix 1.4). There is no `/uploads/...` route and no static mount. Images come only from `GET /api/screenshots/{id}/image`, with a token and a same-organization check.
- **Screenshot delete:** admin only and audited (fix 1.5).
- **"Mark invoice paid" stub:** removed. Checkout takes the organization from the session (fix 1.6).
- **`/api/track`:** removed. Telemetry is accepted only from a worker with an open session (fix 1.7).
- **Desktop agent:** no hidden start-at-login (a tray toggle, off by default), no camera, microphone or location, and capture is visible (fix 1.8).
- **`/clock-in` (dead duplicate route):** removed. Caller-supplied ids are confined to the caller's organization (fix 1.9).
- **Translation services:** denied (R38; later parts).

## Findings

1. **Manager and finance get the worker dashboard.** Only `admin` and `hr`
   reach `/admin` (`frontend/src/App.jsx:96`, `pages/Login.jsx:75`). The API
   scopes managers to their team (Phase 7 1.x), but no screen shows that team.
   This needs a product decision.
2. **Role names are inconsistent.** The backend uses both `manager` and
   `people_manager`, and both `finance_admin` and `payroll_finance_admin`.
3. **Live updates stop on an idle tab.** The `/ws` endpoint (`backend/main.py:1085`) closes before accepting,
   so the browser sees HTTP 403 / close code 1006. The client refreshes its
   token only on code 1008 (`pages/Dashboard.jsx:1144`), so once the 30-minute
   token expires it keeps retrying with the stale token until some other call
   refreshes it. This dates from the initial import. Fix: accept, then close
   with 1008. Not changed here.
4. **Forgot-password says "OTP has been sent" even when no email provider is
   configured.** This is optimistic by design. Locally, the code cannot be
   received, so reset passwords with `create_admin.py`.
5. **Super-admin "Trial Pipeline" shows 0 while the demo organization's
   billing state is Trial.** The card counts signup-pipeline rows, not trial
   subscriptions. Cosmetic.
6. **Spreadsheet formula injection in CSV exports.** See `docs/EXPORTS.md`.
