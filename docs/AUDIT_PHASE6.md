# Temveris Phase 6 audit: read-only reconciliation against the Product Scope v2.0

- Audited: branch `fix-baseline-migrations`, HEAD `2756143` (same commit as `temveris-clean` and `origin/main`), plus 20 uncommitted Phase 5 entries.
- Dates: 27–30 Nov 2026.
- Method:
  - Parts 5 (F16), 3 (F14), 7a (exclusions) and 12a (tenancy) were done by workflow agents, each re-checked by an adversarial verifier (run `wf_d3197c15-368`).
  - The workflow then stopped on a usage limit. Everything else was done by hand in the main session, read-only, with no subagents.
- Evidence: `path:line`; UNVERIFIED marks anything the code could not settle.
- Severities: crit = critical, med = medium.

## Audit completeness

| Section | Status |
|---|---|
| 1 Baseline and map | COMPLETE (contents of `.local-e2e/`, `infrastructure/`, `workers/`, `database/` UNVERIFIED) |
| 2 Register F01–F16 | COMPLETE |
| 3 F14 capture | COMPLETE |
| 4 F15 playback | COMPLETE |
| 5 F16 input | COMPLETE |
| 6 Shared policy | COMPLETE |
| 7 Exclude/defer sweep | PARTIAL (7a complete and verified; 7b covers sizes and reachability but does not list every route) |
| 8 Behavior contract | COMPLETE (DST correctness UNVERIFIED) |
| 9 Evidence model | PARTIAL (same-transaction audit writes and hash coverage UNVERIFIED) |
| 10 Roles and navigation | COMPLETE |
| 11 Copy and claims | PARTIAL (the 9 doc files with hits were not itemised) |
| 12 Independence and security | PARTIAL (licenses summarised, not listed per package) |
| 13 Commercial and F12 | COMPLETE |
| 14 Acceptance coverage | COMPLETE (mapped by test file name; test contents not inspected) |
| 15 Cost inputs | COMPLETE (unknown inputs listed) |
| 16 Risk register | COMPLETE (R1–R37) |
| Final A–D | COMPLETE |

---

## Batch 1 summary (finished parts 5, 3, 7a and 12a; not re-audited)

**F16 verdict: BLOCKED.** It can be reused once the fixes below are made.

| Reason | Evidence | Verifier note |
|---|---|---|
| Window titles, app names and full URLs are collected, sent and stored | `desktop-tracker/main.js:2147-2243`; `browser-tracker.js:124-196`; `browser-extension/` | Extension severity lowered critical→high (5-3): it is not built or shipped |
| The server enforces no session boundary and no input policy | `/tracking/sync`, `/browser/*`, `/api/track` (`backend/main.py:1538-1552`) | none |
| Input data feeds worker scores and a team rank | `employees/router.py:4495-4512`; `intelligence/risk_engine.py:230-254` | none |
| Input counts also travel outside the screenshot upload | — | The auditor said they travel only inside the upload. The verifier says **wrong**: `/browser/heartbeat` and `/browser/event` send key and click counts whatever `screenshot_enabled` says (5-10, claim C11) |
| Reusable core | Key/click counts, cursor-move count and OS idle time never send key content, key codes or coordinates | none |

**Timelapse verdict: it VIOLATES "stills only"** (risks 3-7, 7a-3, 12a-2; no disagreement).
- `POST /api/screenshots/timelapse` encodes stills into an H.264 MP4 (`screenshots/service.py:152-253`).
- Files land in `tracker-data/timelapse/` and are never deleted.
- Any authenticated user of any tenant can stream or delete them (`screenshots/router.py:227-257`).

**Forbidden collectors**

| Data | Stored in | Collector (file:line) | Direct API reachable today? |
|---|---|---|---|
| Window titles | `live_statuses`, `app_sessions`, `activities` | `main.js:2147-2243`; `tracking/router.py:254, 286-338, 1192-1193` | **Yes**: `POST /tracking/sync` (no open-session check, `:279-305`) and `/tracking/screenshot`. Verifier: on by default via `track_apps` |
| App names / app history | as above, plus `activity_windows`; broadcast to the org over WebSocket | same | **Yes** (same routes) |
| URL / tab history | `browser_activities`, `live_statuses` | `browser-tracker.js:124-196`; `browser-extension/`; `browser/router.py:121` | **Yes**: `/browser/heartbeat` and `/event` need no session (`:188-193`); `/browser/history` is readable by any org member (`:232-262`) |
| Legacy telemetry | `activities` | `backend/main.py:1538-1552, 1606-1665` | **Yes**: `/api/track` accepts off-clock and anonymous data (5-9) |
| Key/click counts | `activities`, `activity_windows`, `browser_activities` | `main.js:244-385` | Yes (counts only) |
| Cursor coordinates | not stored | in memory only, to count moves (`main.js:2066-2094`) | No |
| Raw key content | not stored | key code read only to skip modifier keys (`main.js:382`) | No |
| Clipboard | none found | — | UNVERIFIED: one match in `OtpInput.jsx` was not inspected |
| GPS | `work_records` latitude/longitude | `proof_of_work/wec_routes.py:33, 49` | **Yes**, for any authenticated user. Verifier lowered high→medium: no client calls it |
| IP geolocation | none (lookup only) | `backend/main.py:1386` | **Yes**: `/detect-language` needs no login and sends the caller's IP to `http://ip-api.com` in cleartext; `/reports/login-ip` sends login IPs to `ip-api.com/batch` (confirmed) |
| Webcam / mic | none | none | No, but the Electron agent has no permission handler denying them (`main.js:1146-1148`) |
| Scores / rankings | `activity_windows` scores; `activities.productivity_score` | `employees/router.py:4495-4512`; `risk_engine.py:230-254`; `tracking/router.py:1149-1209` | **Yes**: `/api/intelligence/risk-users` for any employee (`intelligence/router.py:75`; core confirmed); input report open to any org member (`reports/router.py:1672`) |

**Endpoints with caller-controlled IDs or skipped tenant checks**

| Endpoint | Problem | Evidence | Severity (auditor → verifier) |
|---|---|---|---|
| `/pow/records`, record-by-ID, validate, dashboard | Readable across tenants by sequential `user_id` | `wec_routes.py:75, 95` | critical / high |
| Timelapse stream and delete | Any tenant's file by predictable filename | `screenshots/router.py:227-257` | critical |
| `/reports/break-governance` | **Returns every tenant's workers' names, emails and break rows**; no `/reports` route checks role | `reports/router.py:2132-2158, 2194-2209` | Found by the verifier; the auditor's claim C11 ("all reports are org-scoped") was REFUTED |
| Screenshot image | Skips the org check for rows with no organization | `screenshots/router.py:109` | high → **medium**. Such rows **can** exist: uploads copy `user.organization_id` (`tracking/router.py:293, 298`) and platform accounts have none (`create_admin.py:106`) |
| Any API, when the admin has no org | All-tenant payroll and fraud data | `auth/service.py:511` | high |
| Commercial checkout | Accepts an org ID from the request body | `checkout.py:196` | high → **medium** (IDs are random) |
| `mark-paid-stub` | Activates a subscription without payment | `checkout.py:225` | high |
| Super-admin via tenant APIs | Standing access to customer data | `leave/router.py:3024` | high |
| `/clock-in/{user_id}` | Caller-supplied `user_id` | `timesheets/time_tracking.py:35` | **Dead, unmounted code** (`clock_session_boundary/__init__.py:10`): remove |

**Public screenshot URLs and bucket settings** (risks 3-4 and 12a-1, critical, no disagreement):
- The screenshots bucket is `public=True` (`storage/service.py:34-42`), and public buckets get public URLs (`service.py:219-230`).
- `/uploads/{filename}` has **no auth** (`backend/main.py:2680-2682`) and is a public static mount in local mode (`:2692`).
- Timelapse files have predictable names (`timelapse_{org}_{user}_{date}.mp4`).

---

## Batch 2: F15 playback, shared policy, roles and navigation

### Section 4: F15 playback

| Check | Finding | Evidence |
|---|---|---|
| Viewer | Admin "Screenshots" gallery (date filter, employee search, app search, lightbox); admin "Time Playback" tab plays a generated MP4 | `components/admin/ScreenshotsTab.jsx:12, 106-107, 218-277`; `TimelapseTab.jsx:43-92` |
| Stills only | Gallery: yes. Playback tab: **no**, it creates new video | `TimelapseTab.jsx:49-58`; `app/screenshots/service.py:152-253` |
| Tie to worker/session/date | Filters on user, date and app name; **no session filter** | `screenshots/router.py:48-58` |
| Capture timestamps | Shown, but always in IST (hard-coded zone) | `ScreenshotsTab.jsx:231, 277` (`fmtTimeIST`) |
| Missing or deleted frames | **No markers.** The timelapse silently skips missing images | `ScreenshotsTab.jsx` (no matches); part 3, item (j) |
| Policy context shown | None found | UNVERIFIED beyond search |
| Who can view | **Any member of the organization.** List, image and delete have no role check; the worker dashboard calls the same organization-wide list | `screenshots/router.py:48-58, 96-109, 166-175`; `pages/Dashboard.jsx:1345, 5124-5129` |
| Cross-tenant | List and delete are scoped to the caller's organization. The image endpoint skips the check for rows with no organization. The timelapse stream and delete accept any logged-in user from any tenant | `router.py:109, 227-257` |
| Direct object URLs | `/uploads/{filename}` has **no auth**. It redirects to the public screenshots bucket, or is a public static mount in local mode | `backend/main.py:2680-2682, 2692`; `storage/service.py:34-42` |
| Access audit | **None** for view, delete or timelapse | `screenshots/router.py` (no audit calls) |
| Export / bulk download | No export route. The UI has a bulk **delete** that sends one DELETE per selected item | `ScreenshotsTab.jsx:37-47` |
| Deletion | Hard delete by any member, with no approval and no log | `router.py:166-175`; risk 3-12 |

### Section 6: Shared policy and worker safeguards

| Requirement | Today | Evidence |
|---|---|---|
| Default OFF | **No.** Capture is on, and so are mouse, keyboard, app, browser and URL tracking ("All default ON to preserve today's always-on behaviour") | `app/settings/router.py:39-51` |
| Interval | 1,800 s (30 min) default, configurable per tenant; the spec's reference is 15 min | `settings/router.py:40` |
| Separate capture and input switches | The flags exist, but the server never reads them. Input counts also travel through `/browser/*` whatever the capture setting | risks 5-8, 5-10 |
| Worker- or device-level controls | Not found; settings are per organization or scope | UNVERIFIED beyond the settings router |
| Purpose, necessity, lawful basis, jurisdiction, impact assessment, notice version | **None exist** | Search found only signup consents (`commercial/consent.py:103`) |
| Notice and acknowledgment | The worker notice is hard-coded and inaccurate. The worker privacy toggles are **never saved**; the verifier found the request model silently drops them | `my_data/router.py:89-137` (3-9); `MyDataModule.jsx:828-850` (3-10) |
| Effective settings visible to the worker | No | risk 3-9 |
| Retention | Per organization, default 30 days. The daily job deletes stored objects but **ignores legal hold, caches and timelapse MP4s** | `storage/retention.py:26-34`; `main.py:169-231`; risk 3-14 |
| Fail closed: client | **No.** Starts with capture on, resets to on at logout, keeps the last value when a fetch fails (verifier narrowed this) | `desktop-tracker/main.js:175, 551-561, 2439-2444` |
| Fail closed: API | **No.** An upload needs only an open clock session; capture setting and break state are ignored | `tracking/router.py:966-1179` (3-2) |
| Revocation or expiry | No policy object has expiry or revocation | none found |
| Automatic outcomes from low or missing activity | **Yes, three.** A 15-minute tracker silence closes the worker's clock session at their last heartbeat (on by default). Low input raises risk/fraud flags. HR alerts fire below an "8:45" daily-hours default (on) | `attendance_policy/resolvers.py:98-119`; `employees/router.py:2556, 3166-3215, 3462`; `intelligence/risk_engine.py:230-254`; `settings/router.py:43-44` |

### Section 10: Roles, permissions, navigation

| Check | Finding | Evidence |
|---|---|---|
| Roles | Free-form `User.role`, default `employee`. Roles checked in code: admin (105), hr (86), super_admin (64), employee (43), owner (42), billing_admin (17), manager (10), support (9), payroll (4), payroll_admin (3), finance (3), hr_admin (2) | `database/models.py:64` |
| Permission system | Each router has its own role helper (usually "admin or hr"). The plan-capability check does **not block** unless `ENTITLEMENT_ENFORCEMENT` is set | `settings/router.py:345-346`; `payroll/router.py:56-57`; `commercial/enforcement.py:356` |
| Spec roles vs code | Worker = employee. Manager exists but is rarely checked. HR = hr. Finance/payroll are barely used. Tenant admin = admin/owner. Platform = super_admin | as above. Manager team/site scoping: UNVERIFIED |
| Monitoring policy vs monitoring viewing | **Not separate.** Changing settings needs admin/hr; viewing screenshots or URLs needs no role | `settings/router.py:266-272`; `screenshots/router.py:48-175`; `browser/router.py:232-262` |
| Manager payroll export by default | No; payroll requires admin/hr | `payroll/router.py:56-57, 206, 253` |
| MFA for privileged users | **Absent.** The only one-time code is for password reset | `auth/service.py:1038` |
| Support console | A separate `/super-admin` portal. Impersonation tokens are **time-bound (5–60 min) and audited**. Super-admins also have standing access to customer data through tenant APIs | `super_admin/router.py:64, 1246, 1257-1259`; `auth/service.py:326-343`; `leave/router.py:3024` (12a-10) |
| Worker navigation | The worker dashboard has "Estimate" (earnings) and "Payslips" tabs, both deferred payroll scope | `pages/Dashboard.jsx:6848-6850` |
| Scores and rankings in the admin UI | "Productivity score", a displayed active % assigned by rank, and a "Risk Users" tab | `pages/AdminDashboard.jsx:1309-1319, 4146-4149, 4365` |
| Route guards | `PrivateRoute` / `AdminRoute`; super-admins are redirected to `/super-admin` | `App.jsx:82-86, 336-353` |

---

## Batch 3: Section 10 completion, Sections 8, 9 and the F12 part of 13

### Section 10, finished items

| Item | Finding | Evidence |
|---|---|---|
| Admin sidebar | Tabs: overview, myteam, screenshots, timesheets, **timelapse**, reports, **offboarding**, activitylog, **appshistory**, **browsercategories**, manageleave, leavesummary, manageholiday, **payroll**, billing, settings, profile, account. No tab is gated by role; the entitlement markers are "purely decorative" | `components/AdminSidebar.jsx:153-179` |
| Missing vs spec (manager/admin) | Schedule, Exceptions, Roles, Policies (monitoring), Integrations, Approved Time/Exports/Reconciliation (finance), and a separate Activity Evidence permission | same file, against Spec F |
| To remove or defer | timelapse, appshistory, browsercategories (excluded); payroll, offboarding (deferred) | same |
| Worker tabs | my-work, timesheet, my-schedule, leave, screenshots, profile, help, holidays, notifications, settings, plus **activity-log, ai-summary, earnings, payroll** | `pages/Dashboard.jsx` (tab ids) |
| Worker gaps | No "Corrections" tab; the screenshots tab is not tied to a policy; earnings, payroll and ai-summary are deferred scope | same |
| Accessibility | 300 `aria-*`, 92 `role=`, but only 22 `htmlFor` for 208 labels / 306 inputs. 169 places set `outline: none` (59 `focus-visible` rules). 86 clickable `div`/`span`. 14 of 34 images have `alt`. No a11y lint or axe tooling. Contrast: UNVERIFIED (not measured) | grep counts over `frontend/src`; `package.json` |

### Section 8: Behavior contract

| Requirement | Today | Evidence |
|---|---|---|
| UTC + IANA zone + local work date | UTC instants only; **no timezone or local-date columns** (computed at query time from the org's zone) | `database/models.py:167-168` |
| Integer durations | Yes (seconds) | `models.py:170-171, 179` |
| DST and overnight | Day bounds come from the org's zone via `_tz.local_day_bounds` | `employees/router.py:3044+`; DST correctness UNVERIFIED |
| One active session | **Not enforced.** `FOR UPDATE` cannot lock a row that doesn't exist yet, and no unique index exists, so two simultaneous first clock-ins can both succeed | `employees/router.py:1500-1507`; `models.py:191-193` |
| Idempotency and version checks | None. A repeat clock-in returns 200 "Already clocked in" | `employees/router.py:1511-1512` |
| Offline device time vs server time | Not captured at clock-in (server clock only) | `employees/router.py:1516` |
| Missing punches | **End times are invented** two ways: forgotten sessions close at the end of their local day, and 15 min of tracker silence closes at the last heartbeat (on by default) | `employees/router.py:3044-3090, 3166-3215`; `attendance_policy/resolvers.py:118-119` |
| Silent deduction | **Tracker offline gaps are subtracted from worked time** | `_worked.py:7-20, 66` |
| Hard-coded hours | 8 h (28,800 s) default; 8 h 45 m (31,500) risk threshold; "8:45" settings default; overtime derived from 28,800 | `attendance_policy/resolvers.py:61`; `risk/router.py:45`; `settings/router.py:43`; `reports/router.py:176` |
| 30-minute alert | Not found; alert thresholds are now resolved per policy | `attendance_alerts.py:15-16, 194` |
| Leave accrual | **Fixed in code: 15 days Annual Leave at 1.25 days/month** | `leave/router.py:78, 125-126` (policy engine `leave/policy.py:289`) |
| Effective dating, earned/reserved/used/available | Not found | `leave/policy.py` (no matches) |
| Comp-time | Validates only format, no future dates, at least one date. **No check the dates were worked, no duplicate-claim block, no cap, no atomic reserve.** It must stay off under the spec | `leave/router.py:2041-2068, 2147` |
| Timesheet approvals | **No submit, approve, return or reopen workflow** in timesheets | route search across `app/` |
| Leave approvals | pending / submitted / approved / rejected; no "returned", "in review" or revisions | `leave/router.py` status values |
| Self-approval | No guard found (only "edit your own request") | `leave/router.py:2742-2745` |
| Corrections | Worker correction requests exist (`POST /corrections`); correction batches after export: none | `my_data/router.py:297` |

### Section 9: Evidence model (PARTIAL)

| Component | Today | Evidence |
|---|---|---|
| Audit record | `AuditLog`: organization, actor, target, entity, action, payload, IP, created_at. **Missing:** actor role at decision time, source channel/reference, received vs captured time, local date, timezone, policy version, previous version, delta, reason, outcome | `database/models.py:790` |
| History protection | **Postgres append-only triggers** (`BEFORE UPDATE/DELETE`) in 12 packages: alert, clock_session_boundary, compliance_evidence, config_versioning, eco_day_alert, eco_ledger_incident, eval_day, eval_event, jurisdiction, policy_version, work_ledger, work_ledger_producer. `audit_logs` has none | `app/alert/append_only_ddl.py` (and 11 more) |
| Hashes / checksums | `hashlib`/sha256 used in active_time, alert, billing, break_classification, break_treatment and commercial modules; what they cover is UNVERIFIED | file list |
| Same-transaction audit writes | UNVERIFIED (not sampled) | none |
| "Immutable" / "tamper" wording | 116 backend files, 11 frontend files; user-facing items in Section 11 | grep counts |

### Section 13, F12 part

| Requirement | Today | Evidence |
|---|---|---|
| CSV worker import (external ID, upsert, preview) | **No worker import.** The closest is the commercial HRIS import (preview/commit); its fields and upsert behaviour are UNVERIFIED. Holidays CSV import also exists | `commercial/routers/admin.py:924-937`; `holidays/router.py:645` |
| Approved-time CSV export | **None.** CSV exports exist only for billing, audit governance and the security center | `billing/router.py:1623, 1665`; `workspace/audit_governance.py:514-541`; `workspace/security_center.py:1123-1142` |
| Formula protection, batch ID, checksum, idempotent retries, reconciliation, correction batches | None found | grep over reports, payroll, timesheets, employees |
| "Exported" vs "paid" | Payroll runs (deferred module) use both statuses | `payroll/router.py:570-571` |

---

## Post 4A (updated): Section 16 and Final A–D

### Section 16: Risk and blocker register (R1–R37)

| ID | Sev | Finding | Evidence | Violates | Fix |
|---|---|---|---|---|---|
| R1 | crit | Window titles and app names collected and exposed | `main.js:2147-2243`; `tracking/router.py:254, 286-338, 1192` | X app history; F16 | Remove collection and columns; reject the fields server-side |
| R2 | crit | URL history: tracker, extension, `/browser/*`, org-wide visibility | `browser-tracker.js:124-196`; `browser/router.py:121, 232-262` | X; F16 | Delete extension, tracker, routes and tables |
| R3 | crit | Scores, rank-based Active %, input-based risk/fraud flags | `employees/router.py:4495-4512`; `risk_engine.py:230-254`; `intelligence/router.py:75`; `AdminDashboard.jsx:1309, 4146, 4365` | X scoring | Remove |
| R4 | crit | Timelapse video plus cross-tenant read/delete | `screenshots/service.py:152-253`; `router.py:227-257` | X video; F15; AT10 | Remove the feature and its dependencies |
| R5 | crit | Public screenshot bucket and unauthenticated `/uploads` | `storage/service.py:34-42`; `backend/main.py:2680-2693` | F14/F15 blocker | Private bucket; authenticated, tenant-checked signed URLs |
| R6 | crit | Any member can list, view and delete all screenshots; unaudited | `screenshots/router.py:48-175` | F15; AT15 | Scope to assigned reviewers; audit views and deletes |
| R7 | crit | Capture and input ON by default; client fails open | `settings/router.py:39-51`; `main.js:175, 551-561` (verifier narrowed 3-3 to high) | F14/F16 | Default OFF; fail closed |
| R8 | crit | Upload ignores capture policy and break state | `tracking/router.py:966-1179` | F14; AT14 | Server-side checks |
| R9 | crit | POW cross-tenant reads; GPS accepted | `wec_routes.py:33-95` | AT10; X GPS (medium) | Remove POW or scope it |
| R10 | crit | `/reports/break-governance` returns all tenants | `reports/router.py:2132-2209` | AT10 | Org filter plus role check |
| R11 | high | Off-clock and anonymous telemetry accepted | `backend/main.py:1538-1552`; `tracking/router.py:279-305` | F16 | Remove legacy route; require an open session |
| R12 | high | Capability gates run in shadow mode only | `commercial/enforcement.py:548-555`; `AdminDashboard.jsx:7162` | X enforcement | Central server-side allowlist |
| R13 | high | IP geolocation over HTTP | `backend/main.py:1386` | X location | Remove |
| R14 | high | Hidden auto-launch plus server-driven capture start | `main.js:723` | Covert capture | Remove or require visible consent |
| R15 | high | Notice hard-coded and false; privacy toggles never saved | `my_data/router.py:89-137`; `MyDataModule.jsx:828-850` | Shared policy | Rebuild from the policy model |
| R16 | high | No capture indicator or pause control | `main.js:1628-1741` | F14 | Build |
| R17 | high | Retention ignores legal hold, caches, MP4s | `backend/main.py:168-330` | AT18 | Extend the retention job |
| R18 | high | Missing activity cuts time: 15-min disconnect auto-close (on); offline gaps deducted | `resolvers.py:118-119`; `employees/router.py:3166-3215`; `_worked.py:7-20` | Shared policy; Spec D | Record an exception instead; stop deducting |
| R19 | high | Invented clock-outs for forgotten sessions | `employees/router.py:3044-3090` | Spec D | Flag a missing punch instead |
| R20 | high | One-active-session race | `employees/router.py:1500-1507`; `models.py:191-193` | AT03 | Partial unique index |
| R21 | high | No-org admin sees all tenants; checkout `mark-paid-stub` | `auth/service.py:511`; `checkout.py:225` | AT10, AT13 | Fix / remove the stub |
| R22 | high | No MFA; standing super-admin access via tenant APIs (impersonation itself is time-bound 5–60 min and audited, `super_admin/router.py:1246, 1257-1259`) | `auth/service.py:1038`; `leave/router.py:3024` | F01; Spec F | MFA (owner decision); remove standing access |
| R23 | high | No media permission handler in the agent | `main.js:1146-1148` | X webcam | Deny by default |
| R24 | med | Hard-coded 8 h / 8 h 45 m / 15 days at 1.25 per month | `resolvers.py:61`; `risk/router.py:45`; `leave/router.py:78, 125` | Spec D | Tenant settings |
| R25 | med | Comp-time unverifiable | `leave/router.py:2041-2068` | Spec D | Disable |
| R26 | med | No timesheet approval workflow; no self-approval guard | route search; `leave/router.py:2742` | F04, F09; AT07 | Build |
| R27 | med | No timezone/local-date columns; no idempotency keys | `models.py:160-194`; `employees/router.py:1511` | Spec D; AT03/AT04 | Add |
| R28 | med | Audit log lacks Spec E fields and DB protection | `models.py:790` | Spec E; AT08 | Add fields and trigger |
| R29 | med | Monitoring policy-admin and viewing not separate; nav not to spec | `settings/router.py:266`; `AdminSidebar.jsx` | Spec F | Separate permissions; spec navigation |
| R30 | med | Playback times hard-coded IST; no gap markers | `ScreenshotsTab.jsx:231, 277` | F15 | Fix |
| R31 | med | Accessibility gaps | grep counts | AT12 | Fix core journeys |
| R32 | high | Inherited ZoikoTime pricing ($8/$15/$25, Verified/Governed/Sovereign) and 14-vs-30-day trial conflict | `alembic/versions/c7e4b1a93f52…:7-9`; `billing/trial.py:58`; `commercial/constants.py:12` | Spec A/G; AT13 | One configurable per-worker package; one trial value |
| R33 | med | AI summary calls an external LLM (`api.anthropic.com`, model from `ZOIKO_AI_MODEL`) | `intelligence/summarizer.py:7, 35-37` | D generative AI | Dormant, denied server-side |
| R34 | med | Unbacked "immutable" / "tamper-evident" copy | `BillingModule.jsx:1984`; `PayrollCalculatorModule.jsx:1138, 1923`; `billing/service.py:296, 302`; `commercial/manifests.py:173`; `knowledge.json:653-659` | Spec E/F copy | Reword or remove |
| R35 | med | Tokens have no issuer/audience claims | `auth/service.py:164, 197` | Spec G | Add issuer/audience |
| R36 | — | Unsigned desktop builds; placeholder update URL | `desktop-tracker/package.json:104-106` | AT19 | NOT CODE (certificate, update host) |
| R37 | low | Licenses to review: psycopg2-binary (LGPL), text-unidecode (GPL/Artistic dual), 12 MPL-2.0, one "(MIT OR GPL-3.0-or-later)" | venv `METADATA`; `package-lock.json` files | Spec G | Review and record |

**Blocks F14:** R5, R7, R8, R14, R15, R16, R17. **Blocks F15:** R4, R5, R6, R30. **Blocks F16:** R1, R2, R3, R7, R11, R12, R18.

### Final A: Summary tables

**(1) KEEP**
- Clock sessions in UTC with integer seconds (`models.py:167-171`).
- Append-only triggers in 12 packages.
- The per-org settings cascade and retention mechanism.
- Payroll's admin/hr guard.
- Policy-resolved attendance alerts (`attendance_alerts.py:15, 194`).
- Still-image capture via `desktopCapturer`.
- Invitations and password reset (`employees/router.py:203, 567`; `auth/service.py:771, 972, 1192`).
- Time-bound, audited impersonation (`super_admin/router.py:1246, 1257-1259`).
- Hosted Stripe Checkout, with no card data in the app (`billing/router.py:584, 1056`).

**(2) ADAPT**

| Item | Gap |
|---|---|
| Time capture | One-session constraint, idempotency, timezone/local-date columns, device time, no invented clock-outs, no offline deduction |
| Screenshot capture | Default OFF, fail closed, server enforcement |
| Gallery playback | Assignment scoping, audit, missing/deleted markers, timezone display |
| Input counters | Aggregates only, session boundaries, input states |
| Leave | Configurable accrual, balance categories, effective dating, states |
| Audit log | Spec E fields, protection |
| Roles and navigation | Separate permissions, manager scoping, spec surfaces, six capability labels |
| Worker My Data | Real notice and effective settings |
| Retention job | Legal hold, derived copies |
| Billing / commercial | One per-active-worker package; one trial value; enforce entitlements server-side |
| Auth tokens | Issuer/audience claims |
| Copy | Approved monitoring copy; remove unbacked claims |

**(3) BUILD: new construction**

| Build | Why it is new |
|---|---|
| Timesheet submit / approve / return / reopen with revisions and locking | No workflow exists |
| Approved-time CSV export (batch ID, checksum, schema version, formula protection, reconciliation, correction batches) | None exists |
| Worker CSV import (validate, preview, upsert by external ID) | None exists; HRIS import fit is UNVERIFIED |
| Monitoring policy model (purpose, lawful basis, jurisdiction, notice version, impact assessment, scope, retention, reviewers, activation, expiry, revocation, acknowledgments) | No fields exist |
| Fail-closed client check plus a central server-side feature allowlist | Only shadow checks exist |
| Capture status indicator and worker pause control | Absent |
| Missing/deleted frame markers in the viewer | Absent |
| One-active-session DB constraint and idempotency keys | Absent |
| Electron media-permission deny handler | Absent |
| MFA for privileged users | Absent |
| Optional allocation codes (F08) | Absent |

**(4) REMOVE**
- `browser-extension/`, `desktop-tracker/browser-tracker.js`, and app/title collection in `main.js`.
- `/browser/*` routes; the `browser_activities` and `app_sessions` tables; URL/title/app columns (by migration).
- Timelapse (service, routes, `TimelapseTab.jsx`, imageio/imageio-ffmpeg/numpy).
- Scores, rankings and risk flags, and their UI tabs; `app_review`.
- Legacy `/api/track`.
- IP geolocation lookups.
- POW GPS fields.
- The `appshistory` and `browsercategories` tabs.
- Dead `timesheets/time_tracking.py`.
- `mark-paid-stub`.
- The inherited price catalog and Kairos pricing/authenticity text.

**(5) DISABLE / DEFER-DORMANT** (deny server-side through the allowlist)
- Payroll (admin payroll, worker Earnings and Payslips tabs), offboarding, the AI summary and `ai`.
- Google SSO routes (no UI).
- Disconnect auto-close and risk alerts: off by default.
- Comp-time.

**(6) BLOCKED / UNVERIFIED**
- Blocked: F14, F15 and F16 releases.
- Unverified: DST correctness, same-transaction audit writes, hash coverage, HRIS import fit, contrast, `.webp` conversion step, upload size limit, directory site/manager/timezone fields, the 9 doc files with claims, contents of `.local-e2e/`, `infrastructure/`, `workers/` and `database/`.

### Final B: Plan by gate

| WP | Scope | Decision |
|---|---|---|
| P1.1 | Remove URL/app/title collectors, routes, tables + migration + negative tests (AT02) | AUTO |
| P1.2 | Remove scores, rankings, risk flags, `app_review` and UI | AUTO |
| P1.3 | Remove timelapse and its dependencies | AUTO |
| P1.4 | Remove IP geolocation; POW GPS or the whole POW module | **POW: NEEDS DECISION** |
| P1.5 | Close public screenshot access (private bucket, authenticated signed URLs) | AUTO |
| P1.6 | Cross-tenant fixes (R9, R10, R21, null-org) + AT10 tests | AUTO |
| P1.7 | Central allowlist (deny X/D server-side) | AUTO |
| P1.8 | Electron media deny; remove hidden auto-launch | AUTO |
| P1.9 | Copy and claims (R34; Section 11) | AUTO |
| P1.10 | Remove inherited pricing, `mark-paid-stub`, dead `time_tracking.py` | AUTO |
| P2.1 | Monitoring policy model, activation validation, acknowledgments | **NEEDS DECISION** (defaults: jurisdiction, retention, interval) |
| P2.2 | Default OFF; fail closed at client, API and jobs; indicator and pause (AT14, AT17) | AUTO |
| P2.3 | Playback scoping, audit, markers, timezone display (AT15) | AUTO |
| P2.4 | Input aggregates, states, session boundaries (AT16) | AUTO |
| P2.5 | Time contract fixes (R18–R20, R27) (AT03, AT04) | AUTO |
| P2.6 | Hard-coded rules to tenant settings | AUTO |
| P2.7 | Timesheet approval workflow (AT07) | AUTO |
| P2.8 | Approved-time export and correction batches (AT09) | AUTO |
| P2.9 | Worker CSV import | AUTO |
| P2.10 | Audit fields and protection (AT08) | AUTO |
| P2.11 | Roles, permissions, navigation | AUTO |
| P2.12 | Comp-time | **NEEDS DECISION** |
| P2.13 | One per-active-worker package with placeholder price; one trial value (AT13) | **NEEDS DECISION** (price, billable activity) |
| P3 | AT01–AT19 tests; MFA (**NEEDS DECISION**); token issuer/audience; accessibility; secret and license scans | mixed |
| P4 | Docs, handover, cost model. NOT CODE: signing, update channel, backups, penetration test, legal, Stripe merchant account, support mailbox | owner |

### Final C: Questions for the owner

1. Launch jurisdictions?
2. Default retention (currently 30 days)?
3. Capture interval (the spec's reference is 15 min; the code default is 30)?
4. Price and billable-activity definition?
5. Which desktop OS to support (Windows and macOS paths exist)?
6. Which roles to keep (billing_admin, payroll, finance, support)?
7. Does comp-time ship?
8. Domain and legal entity?
9. Keep the POW module?
10. Keep Kairos?
11. MFA approach (for example TOTP)?
12. Disconnect auto-close: drop it, or keep it as an exception flag only?
13. Support contact address?
14. Stripe merchant account owner?
15. AI summary: keep dormant or remove?

### Final D: Top 10 risks

1. Public screenshot URLs (R5).
2. Cross-tenant `/reports/break-governance` (R10).
3. POW and timelapse cross-tenant access (R9, R4).
4. URL, app and title collection visible org-wide (R1, R2).
5. Scoring and rankings (R3).
6. Default-on capture, a fail-open client, and no server enforcement (R7, R8).
7. Unrestricted, unaudited screenshot view and delete (R6).
8. Missing activity cutting recorded time, and invented clock-outs (R18, R19).
9. `mark-paid-stub`, no-org admin access, and inherited pricing (R21, R32).
10. No MFA and standing super-admin access (R22).

---

## Post 4B: supporting sections

### Section 7 (part 7b): Deferred modules, remove vs keep dormant

| Module | Size / tables / test files | What it is | Recommendation | Cost: remove vs dormant |
|---|---|---|---|---|
| payroll | 1,396 lines / 0 / 10 | Payroll runs, payslips; worker "Estimate" and "Payslips" tabs (`Dashboard.jsx:6848-6850`) | **DORMANT, denied server-side**; hide the tabs | M / S |
| offboarding | 9,031 / 22 tables / 21 | Full offboarding lifecycle, created at startup (`main.py:550`) | **DORMANT** (deferred HR suite) | L / S |
| commercial | 13,889 / 20 tables / 95 | Signup, checkout, CRM/billing stubs, HRIS import | **ADAPT** the signup/provisioning parts; **remove** `mark-paid-stub` (`checkout.py:225`) | L / M |
| billing | 7,152 / — / 51 | Stripe subscriptions, dunning | **ADAPT** to one per-worker package | — / — |
| kairos | 2,049 / 4 tables / 5 | **Rule-based** keyword matcher (`kairos/__init__.py:5`), not generative | KEEP if wanted, but its knowledge text needs rewriting (see claims) | S / S |
| intelligence (AI summary) | 1,916 / — / 15 | **Generative AI**: calls Claude when `ANTHROPIC_API_KEY` is set (`intelligence/summarizer.py:7, 35-37`); also risk scoring | **REMOVE** the scoring (X); **DORMANT** the AI summary (D) | M / S |
| ai | 340 / — / 2 | AI helper router | DORMANT with intelligence | S / S |
| proof_of_work | 1,762 / — / 2 | POW records, GPS, cross-tenant reads | **REMOVE**, or rebuild scoped (owner decision) | M / M |
| app_review | 793 / — / 0 | Productivity classification | **REMOVE** (X) | S / — |
| browser | 730 / — / 2 | URL/tab collection | **REMOVE** (X) | S / — |
| SSO | 5 Google routes (`auth/sso.py:275-412`); the UI has no button | — | **DORMANT** (custom SSO deferred) | S / S |
| SCIM | Mentioned only (commercial constants, entitlements, signup); no routes | — | Nothing to remove | — |

### Section 11: Copy, claims and branding residue

| Text | Location | Proposed change |
|---|---|---|
| "Billing audit events are immutable…" | `frontend/src/components/BillingModule.jsx:1984` | "Billing audit events are recorded in the audit log." Drop "immutable" unless backed |
| "immutable calculation snapshot" / "immutable audit event" | `PayrollCalculatorModule.jsx:1138, 1923` | Payroll is deferred; hide it, or reword neutrally |
| "tamper-evident logs" / "Tamper-evident audit logs" (plan text) | `backend/app/billing/service.py:296, 302` | Remove, or "audit logs" |
| "Tamper-evident provenance" | `commercial/manifests.py:173` | "Recorded provenance" |
| "Work Authenticity / tamper detection" | Kairos `knowledge.json:653-659` | Remove (tied to scoring, X) |
| Inherited pricing text ("Verified — $8/user/month…") | Kairos `knowledge.json:1655` | Replace with the new package (placeholder) |
| "No keystroke content is stored" | `MyDataModule.jsx:531` | Accurate (counts only). Replace with the approved copy: "Optional, policy-controlled screenshot evidence and aggregate keyboard/mouse activity. No keylogging or covert monitoring." |
| "Does not constitute consent…" | `MyDataModule.jsx:1574` | Keep; it matches the spec |
| SOC 2 / ISO 27001 | `knowledge.json:251-252` are "do_not_claim" guards | OK; the `BillingModule.jsx:2412` placeholder text listing SOC 2/GDPR is a hint, not a claim |
| Absolute "no screenshots / non-surveillance" claims | None found on user-facing surfaces | The 9 doc files were not itemised (UNVERIFIED) |
| "zoiko" residue | **102 non-test files** (top: commercial 24, offboarding 15, billing 15) | `TEMVERIS_TODO.md` lists the internal keys and logger names kept on purpose; not re-checked file by file |
| Inherited pricing | `alembic/versions/c7e4b1a93f52…:7-9`: Verified $8, Governed $15, Sovereign $25 per user/month | Replace with one configurable package |
| Trial conflict | `billing/trial.py:58` (**14 days**) vs `commercial/constants.py:12` (**30 days**) | One configurable value |
| Six-domain labels (Capture, Plan, Govern, Evidence, Understand, Integrate) | Not used in navigation (`AdminSidebar.jsx` tabs) | Build |

### Section 12 (parts 12b/12c): Independence, secrets, licenses

| Item | Finding | Evidence |
|---|---|---|
| Auth tokens | Signed with `SECRET_KEY`, 30-minute access tokens; **no issuer or audience claims** | `auth/service.py:164, 197` |
| Secrets | `SECRET_KEY` has no fallback. The unsubscribe signer has a dev fallback, reachable only if `SECRET_KEY` is missing (low) | `auth/service.py:157`; `notifications/suppression.py:41-46` |
| Refresh cookie | Named `zt_refresh` (inherited prefix) | `backend/.env.example` |
| External services | AI summary → `api.anthropic.com`; IP geolocation → `ip-api.com` | `summarizer.py:36`; `backend/main.py:1386` |
| Desktop updates and signing | Update URL is a placeholder; **no code-signing or notarization config** | `desktop-tracker/package.json:104-106` |
| Card data | Stripe Checkout only (hosted), including card updates; no card fields in the app | `billing/router.py:584, 1056-1084` |
| JS licenses | Frontend: 483 MIT, 41 ISC, 33 Apache, **12 MPL-2.0**, BSD. Desktop: MIT/ISC/Apache/BSD/BlueOak/WTFPL. **One dual "(MIT OR GPL-3.0-or-later)"** (MIT can be chosen) | `package-lock.json` files |
| Python licenses | **psycopg2-binary 2.9.12 (LGPL)**, **text-unidecode 1.3 (GPL/Artistic dual)** to review; all others non-copyleft | venv `METADATA` files |
| Tenant notes beyond Batch 1 | `/reports/*` routes check no role; app names are broadcast to the whole org over WebSocket | 12a verifier; risk 3-8 |

### Section 13: Commercial part

| Item | Finding | Evidence |
|---|---|---|
| Plans and prices | Inherited ZoikoTime catalog: 3 per-user plans with seat caps 25/100/unlimited | `c7e4b1a93f52…:7-9` |
| Card handling | Hosted Stripe Checkout: **compliant** | `billing/router.py:584, 1056` |
| Trial | **Conflict: 14 vs 30 days** | `billing/trial.py:58`; `commercial/constants.py:12` |
| Activation without payment | `mark-paid-stub` | `checkout.py:225` |
| What must change | One package priced per active worker, with price, currency, interval, trial and billable activity configurable; remove the inherited catalog; one trial value | Spec G |

### Section 14: Acceptance coverage (by test file name; test contents not inspected)

| AT | Existing tests | Gap |
|---|---|---|
| 01 | `test_self_service_tenant_provisioning`, `test_super_admin_provisioning_characterization`, `test_tenant_isolation` | Invite plus role-assignment end-to-end (UNVERIFIED) |
| 02 | **none** | New negative tests for every collector (M) |
| 03 | `test_desktop_clock_in`, `test_clock_session_boundary` | Concurrency race (M) |
| 04 | `test_timezone_hardening` | DST and overnight cases (M) |
| 05 | `test_schedule_*`, `test_attendance_policy`, `test_policy_version`, `test_multi_tenant_policy` | Tolerance variation (S) |
| 06 | `test_leave_*` (proration, balance, monthly limit, worked evidence), `test_comp_leave_notice` | Comp-time duplicate and cap (needs the feature) |
| 07 | **none** | Needs the approval workflow (L) |
| 08 | `test_append_only_class_a`, `test_compliance_evidence`, `test_policy_version` | `audit_logs` protection (M) |
| 09 | **none** | Needs the export feature (L) |
| 10 | `test_tenant_isolation`, `test_phase3_cross_tenant_http`, `test_phase6_tenant_guards`, `test_billing_*tenant*`, `test_reports_cache_tenant_isolation`, `test_null_org_isolation`, `test_offboarding_tenant` | break-governance, POW, timelapse, screenshot cases (M) |
| 11 | none | Manual / infrastructure |
| 12 | none (no a11y tooling) | Manual audit plus axe (M) |
| 13 | `test_subscription_ops`, `test_subscription_configure`, `test_billing_webhook_idempotency`, `test_webhook_security`, `test_signup_*` | New package model (M) |
| 14 | `test_screenshot_layer6` (scope UNVERIFIED) | Full capture gating (M) |
| 15–17 | **none** | Playback auth, input minimisation, policy activation (M each) |
| 18 | none for screenshots (`test_worker_history_retention` is another domain) | Objects, derived copies, legal hold (M) |
| 19 | none | Manual / infrastructure |

### Section 15: Cost and storage inputs

| Input | Value | Evidence |
|---|---|---|
| Interval | 1,800 s default (30 min), per tenant | `settings/router.py:40` |
| Image format | PNG, resized client-side with quality "good" (stored as `.webp` according to a code comment; conversion step UNVERIFIED) | `desktop-tracker/main.js:2307-2311, 2347, 2375`; `backend/main.py:242` |
| Thumbnails | None generated (`thumbnail=None`) | `screenshots/router.py:86-87` |
| Retention | 30 days default (`RETENTION_DAYS`) | `storage/retention.py:31-34` |
| Upload size limit | None found | `tracking/router.py` (UNVERIFIED) |
| Egress | Redirect to a storage URL, or a static mount locally | `backend/main.py:2680-2692` |
| **Unknown** | Average bytes per capture, capture resolution, replicas/backups, bandwidth, viewer load | — |

Model: workers × hours/day × (3600 / interval) × bytes × retention days. Bytes and replicas are the missing inputs.

---

## Section 1: Baseline and map

**Branch / HEAD:** `fix-baseline-migrations` at `2756143` "Initial commit - Temveris". That is the same commit as `temveris-clean` and `origin/main`, plus 20 uncommitted Phase 5 entries.

**Folder tree** (3 levels, vendored folders pruned)

| Path | Contents |
|---|---|
| `.github/workflows/` | `ci.yml` (pull requests to main/develop, manual), `deploy.yml` (**every push to main**), `deploy-dev.yml` (push to develop, manual), `release-desktop.yml` (tags, manual) |
| `backend/` | `alembic/` (95 revisions including the uncommitted baseline), `app/` (71 packages, below), `core/`, `database/`, `scripts/`, `tests/` (197 test files), `utils/`, `main.py`, `start.sh`, one-off scripts (`create_admin.py`, `create_test_user.py`, `put_all_on_leave_today.py`, `run_eco_*_pass.py`) |
| `frontend/` | `public/`, `src/`: `pages/` (34), `components/` (41), `KAIROS/`, `__tests__/` (59 test files), `api/`, `assets/`, `context/`, `entitlements/`, `lib/`, `utils/` |
| `desktop-tracker/` | `main.js`, `preload.js`, `browser-tracker.js`, `scripts/` (dev, publish-update), `__tests__/` (1 test), `assets/`, `RELEASE.md` |
| `browser-extension/` | `manifest.json`, `background.js`, `content.js`, `popup.html`, `popup.js`, `README.md`, `icons/` |
| `docs/` (18 files) | including `SETUP.md` (Phase 5, uncommitted) and this file |
| `runbooks/` | `recovery/`, `work-schedule-deployment-playbook.md` |
| `tracker-data/` | Local runtime files (`uploads/`, `leave-attachments/`, `org/`): **git-ignored, 0 tracked** (`.gitignore:75`) |
| Other folders | `.local-e2e/` (3 tracked files), `infrastructure/`, `workers/`, `database/` (1 tracked file each), `brand/` (2), `.claude/` (0): contents UNVERIFIED |
| Root files | `Dockerfile`, `Dockerfile.slim`, `docker-compose.yml`, `TEMVERIS_TODO.md` |

**`backend/app` packages (71).** The number is how many times `backend/main.py` references the package. A **0** means it is not wired as a router in `main.py`: it is either a library used by other packages or dormant.

| Package | main | Purpose |
|---|---|---|
| active_time | 1 | Active-time engine (scores, display %) |
| activity_log | 1 | Per-user event timeline |
| ai | 1 | AI daily-summary endpoint |
| alert | 0 | ECO notification record (append-only) |
| app_review | 2 | App productivity classification (X) |
| attendance | 0 | Attendance helpers (no docstring) |
| attendance_policy | 0 | Attendance thresholds |
| auth | 3 | Login, tokens, SSO, password reset |
| billing | 8 | Stripe subscriptions, invoices, dunning |
| break_classification | 0 | Break provenance |
| break_treatment | 0 | Break-treatment profile |
| breaks | 2 | Breaks router |
| browser | 1 | URL/tab activity (X) |
| clock_session_boundary | 0 | Session-boundary provenance (append-only) |
| commercial | 5 | Signup, checkout, entitlements, CRM |
| compliance_evidence | 0 | ECO compliance evidence |
| config_first_capture | 0 | First configuration version |
| config_versioning | 0 | Effective-dated configuration (append-only) |
| departure_resolution | 0 | ECO departure resolution |
| desktop | 1 | Desktop release metadata |
| early_clock_out | 0 | Early clock-out (ECO) |
| eco_day_alert | 0 | ECO day alert |
| eco_day_view | 1 | ECO day read contract |
| eco_driver | 0 | ECO calculation driver |
| eco_ledger_incident | 0 | ECO incident primitive |
| eco_threshold | 0 | ECO weekly threshold reader |
| eco_threshold_capture | 0 | ECO threshold writer |
| eco_view_authority | 0 | ECO read authority |
| email_assets | 0 | Email images |
| employees | 1 | Employees, clock in/out, invites, team views |
| enablement_gates | 0 | ECO enablement gates |
| eval_day | 0 | ECO day evaluation |
| eval_event | 0 | ECO threshold lifecycle |
| eval_week | 0 | ECO weekly shortfall |
| events | 1 | Event bus |
| help | 1 | Worker help |
| holidays | 1 | Holidays (+ CSV import) |
| intelligence | 1 | Risk scoring and AI summary |
| jurisdiction | 0 | Jurisdiction mapping (append-only) |
| kairos | 1 | Rule-based chatbot |
| leave | 1 | Leave management |
| leave_intervals | 0 | Intraday leave |
| my_data | 1 | Worker My Data (privacy, corrections) |
| notification_platform | 0 | Notification platform boundary |
| notifications | 1 | Worker notifications |
| offboarding | 4 | Offboarding lifecycle (D) |
| org | 2 | Organization settings, teams |
| payroll | 1 | Payroll (D) |
| policy_version | 0 | Policy versions (append-only) |
| profile | 1 | Profile |
| proof_of_work | 2 | POW records with GPS |
| recipient_authority | 0 | ECO recipient authority |
| reports | 1 | Reports |
| requirement_resolution | 0 | Fail-closed requirement resolution |
| risk | 1 | Risk router |
| rollout | 0 | Rollout controls |
| schedule | 1 | Schedules |
| schedule_policy | 0 | Work-schedule policy |
| screenshots | 1 | Screenshot list/image/delete/timelapse |
| settings | 1 | Settings, including monitoring flags |
| storage | 4 | Local/Supabase storage |
| super_admin | 1 | Platform portal |
| timesheets | 0 | **Dead code** (`time_tracking.py` unmounted) |
| tracking | 1 | Desktop tracker ingest |
| wec | 1 | Work Evidence Chain |
| work_ledger | 0 | Sealed work-state ledger (append-only) |
| work_ledger_producer | 0 | Ledger producer |
| worker_context | 0 | Worker context history |
| worker_settings | 1 | Worker settings |
| working_day_classifier | 0 | Working-day classifier |
| workspace | 3 | Workspace settings, audit governance, security center |

**Frontend pages (34)**
- **Auth and onboarding:** Login, ForgotPassword, ResetPassword, SetPassword, VerifyEmail, VerifyOtp, InviteSignup, Onboarding, OrganizationSetup, WorkspaceActivation, Start, SsoCallback, Unsubscribe, LanguagePage.
- **Worker:** Dashboard, ElectronDashboard, MyWorkingTime, LeavePage, Profile, AccountSettings, SettingsPage, MyTeam.
- **Admin and platform:** AdminDashboard, AdminLeave, AdminOffboarding (D), CommercialAdmin, SuperAdmin.
- **Billing:** SubscriptionConfigure, SubscriptionConfirmed, ContactSales.
- **Downloads:** DownloadApp, LinuxInstallGuide, MacInstallGuide.
- **Former workers:** FormerWorkerPortal (D).

**Components (41):** the folders `admin/`, `auth/`, `activation/`, `install/`, `intelligence/`, `leave/`, `offboarding/` and `workspace/`, plus single components such as `AdminSidebar`, `BillingModule`, `ClockInWidget`, `MyDataModule`, `MyScheduleTab`, `ReportsSection`, `ActivityLog`, `PayrollCalculatorModule` (D), `FloatingAssistantBot` (Kairos), `ImpersonationBanner` and `TimezoneCombobox`.

**Tests:** 197 backend test files (last full run: 7,211 passed / 39 failed / 2 skipped), 59 frontend test files, 1 desktop test.

## Section 2: Reconciliation register F01–F16

| ID | Feature | Repo paths | Status (evidence) | Depends | Tests | ACTION | Gaps vs spec | Size | Exit |
|---|---|---|---|---|---|---|---|---|---|
| F01 | Onboarding & identity | `commercial/routers/signup.py`; `super_admin/router.py:1492`; `employees/router.py:203, 567`; `auth/service.py:771, 972, 1192`; `settings/router.py` | PARTIAL: signup, provisioning, invitations and reset exist; **no MFA** | — | `test_self_service_tenant_provisioning`, `test_super_admin_provisioning_characterization`, `test_signup_*` | ADAPT + BUILD (MFA) | "MFA for privileged users" | M | MFA enforced for admins; AT01 |
| F02 | Workforce directory | `employees/router.py`; `org/router.py`; `schedule_policy/`; join date `users.official_start_date` (`backend/main.py:448-467`) | PARTIAL: directory, teams and work patterns exist; **no import/export**; site, manager and timezone fields UNVERIFIED | F01 | UNVERIFIED | ADAPT + BUILD (import) | "import/export"; leave dates | M | F12 import; spec fields |
| F03 | Time capture | `employees/router.py:1449, 1636`; `breaks/router.py`; `models.py:160-194`; `ClockInWidget.jsx` | PARTIAL: clock-in/out and breaks work, but has the race, no idempotency, no device time, invented clock-outs and offline deduction | — | `test_desktop_clock_in`, `test_clock_session_boundary`, `test_timezone_hardening`, `test_early_clockout` | ADAPT | R18–R20, R27 | M | AT03, AT04 |
| F04 | Timesheets | `Dashboard.jsx` timesheet tab; `MyWorkingTime.jsx`; `app/timesheets/` (dead) | PARTIAL: views and totals; **no submission or approval status**; corrections exist (`my_data/router.py:297`) | F03 | UNVERIFIED | BUILD + ADAPT | "submission, approval status" | L | AT07 |
| F05 | Attendance & overtime | `attendance_policy/`; `attendance_alerts.py`; `early_clock_out/`; `reports/router.py:176` | PARTIAL: policy resolvers exist; hard-coded 8 h / 8 h 45 m / overtime defaults | F03, F06 | `test_attendance_policy`, `test_absent_cutoff_policy`, `test_attendance_alert_roles` | ADAPT | "tenant-configured thresholds"; early departure (UNVERIFIED) | M | AT05 |
| F06 | Scheduling | `schedule/`; `schedule_policy/`; `MyScheduleTab.jsx` | PARTIAL: schedules exist; publish and planned-vs-actual UNVERIFIED; no admin Schedule tab | F02 | `test_schedule_*` | ADAPT | "publish", "team/site calendar" | S | AT05 |
| F07 | Leave | `leave/router.py`; `leave/policy.py`; `leave_intervals/`; `LeavePage.jsx`; `AdminLeave.jsx` | PARTIAL: fixed 15 days at 1.25/month; no effective dating or balance categories; comp-time unverifiable | F02 | `test_leave_*` (~15 files), `test_comp_leave_notice` | ADAPT; comp-time DEFER | R24, R25 | M | AT06 |
| F08 | Projects / cost centers | none | ABSENT: no allocation-code model | F03 | none | BUILD (minimum) | "optional allocation codes" | S | Codes on records and in export |
| F09 | Approvals & exceptions | `leave/router.py`; payroll and offboarding approvals (deferred) | PARTIAL: leave only; no timesheet approvals, return, reopen, revisions or self-approval guard | F04, F07 | none | BUILD | R26 | L | AT07 |
| F10 | Evidence history | `models.py:790` (AuditLog); 12 append-only packages; `activity_log/`; `workspace/audit_governance.py:514-541` | PARTIAL: Spec E fields missing; `audit_logs` unprotected | F03, F09 | `test_append_only_class_a`, `test_compliance_evidence`, `test_policy_version` | ADAPT | R28 | M | AT08 |
| F11 | Reports | `reports/router.py`; `ReportsSection.jsx` | PARTIAL: no role checks; one cross-tenant report; input reports (X); no approval-backlog or export-status reports | F04, F09, F12 | `test_reports_cache_tenant_isolation` | ADAPT + REMOVE (X) | spec report list | M | Scoped spec reports |
| F12 | External handoff | none (HRIS import `commercial/routers/admin.py:924-937`, fit UNVERIFIED) | ABSENT | F02, F04, F09, F10 | none | BUILD | the whole F12 contract | L | AT09 |
| F13 | Administration / billing | `settings/`; `workspace/`; `super_admin/`; `billing/` (`:584, 1056`); `commercial/` | PARTIAL: hosted checkout is fine; inherited plans; trial conflict; `mark-paid-stub`; entitlements in shadow mode only | F01 | `test_subscription_*`, `test_billing_*`, `test_webhook_security` | ADAPT | one per-active-worker package; support contact | M | AT13 |
| F14 | Screenshot capture | `desktop-tracker/main.js:2300-2380`; `tracking/router.py:966-1209`; `storage/service.py:34-42`; `settings/router.py:39-41` | PARTIAL, **release blocked** (R5, R7, R8, R14–R17) | P1.7, P2.1 | `test_screenshot_layer6` | ADAPT | default OFF, fail closed, private storage, indicator, notice, retention | L | AT14, AT17, AT18 |
| F15 | Playback | `ScreenshotsTab.jsx`; `TimelapseTab.jsx`; `screenshots/router.py` | PARTIAL, **blocked** (R4, R5, R6, R30) | F14 | none | ADAPT + REMOVE timelapse | assigned reviewers, audit, markers, stills only | M | AT15 |
| F16 | Input activity | `main.js:244-392, 2066-2094`; `tracking/router.py`; `activity_windows` | **BLOCKED** (R1–R3, R7, R11, R12, R18) | P1 removals, P2.1 | none | ADAPT after REMOVE | aggregates, session boundaries, states | M | AT16 |

**Sub-requirements**

- **F01**
  - Invitations: **exist** (`employees/router.py:203` invite, `:567` resend; `auth/service.py:771` set-password).
  - Password reset: **exists** (`auth/service.py:972, 1192`).
  - MFA for privileged users: **absent**. The only one-time code is for password reset (`:1038`); the former-worker portal has its own MFA (`offboarding/constants.py:301`).
  - Self-service signup: exists (Turnstile-gated).
  - Assisted provisioning: exists.
  - Tenant settings: exist (`settings/router.py:266-428`).
- **F02**
  - Import/export: **absent** (only the commercial HRIS import and the holidays CSV import, `holidays/router.py:645`).
  - Work patterns: exist via `schedule_policy/` (detail UNVERIFIED).
  - Join date: `official_start_date`.
  - Leave date: only via offboarding, a deferred module (UNVERIFIED as a directory field).
- **F13**
  - Support contact: a placeholder, `support@temveris.example` (`TEMVERIS_TODO.md:22`).
  - Entitlements: `commercial/entitlements.py`, but enforcement is shadow-only (`commercial/enforcement.py:548-555`).
  - Separate merchant: your own Stripe account via environment variables (`billing/router.py:18`), which is NOT CODE.
  - Card data: hosted Checkout only.

**Previously UNVERIFIED, now settled**
- `/clock-in/{user_id}` is dead and unmounted (`clock_session_boundary/__init__.py:10`): remove it as dead code.
- Screenshot rows with no organization **can** exist (`tracking/router.py:293, 298`; platform accounts have no organization, `create_admin.py:106`). How many exist depends on the data.
- Impersonation is **time-bound (5–60 min) and audited** (`super_admin/router.py:1246, 1257-1259`).
- SCIM is only mentioned, not implemented.
- Invitations exist.
