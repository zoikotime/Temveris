# Reconciliation register

Working register for Phase 7, built from `docs/AUDIT_PHASE6.md` (the Phase 6 audit against the Product Scope v2.0).

- Evidence is `path:line` at the audit baseline, commit `2756143`. Line numbers move as Phase 7 changes the code. Each task re-checks its evidence before changing anything.
- Each Phase 7 commit updates the rows it closes. The commit subject carries the task number, for example `fix(1.1): ...`.

**Status values**
- open
- in progress
- done (task)
- blocked
- NOT CODE: needs an account, certificate, legal review or pilot.

**Actions**
- KEEP
- ADAPT
- BUILD
- REMOVE
- DENY-DORMANT: the code stays, but the server denies it by default.

**Size**
- S, M, L, from the audit.

## 1. Features F01–F16

| ID | Feature | Today (audit) | Evidence | Action | Task | Size | Exit criterion | Exit status |
|---|---|---|---|---|---|---|---|---|
| F01 | Onboarding and identity | PARTIAL: signup, provisioning, invitations and reset exist; no MFA | `commercial/routers/signup.py`; `super_admin/router.py:1492`; `employees/router.py:203, 567`; `auth/service.py:771, 972, 1038, 1192` | ADAPT + BUILD (MFA) | 5.5, 5.7 | M | TOTP MFA enforced for privileged roles; AT01 | open |
| F02 | Workforce directory | PARTIAL: directory, teams, work patterns; no import/export; site, manager and timezone fields UNVERIFIED | `employees/router.py`; `org/router.py`; `schedule_policy/`; `backend/main.py:448-467` | ADAPT + BUILD (import) | 5.3a | M | CSV import (F12); spec fields | open. Gap (owner, 1.5): no site model and no explicit manager assignment; manager scope is `User.team` = a team the manager heads |
| F03 | Time capture | PARTIAL: one-session race, no idempotency, no device time, invented clock-outs, offline deduction | `employees/router.py:1449, 1500-1516, 1636, 3044-3215`; `models.py:160-194`; `_worked.py:7-20` | ADAPT | 4.1, 4.2 | M | AT03, AT04 | done (4.1, 4.2): one open session enforced by the database, idempotent clock-in/out, zone, local date and device time recorded (4.1); a forgotten clock-out is flagged and counts nothing until an admin sets it, clock-out keeps a session that crossed midnight, offline time is recorded and not deducted (4.2) |
| F04 | Timesheets | PARTIAL: views and totals; no submission or approval status; corrections exist | `MyWorkingTime.jsx`; `Dashboard.jsx` timesheet tab; `my_data/router.py:297` | BUILD + ADAPT | 4.5 | L | AT07 | done (4.5): a timesheet is one worker's week (the workspace's week start), built from recorded time by the shared session rule plus adjustments, with forgotten clock-outs shown; the worker submits a finished week from My Timesheet and sees its status, the reviewer's reason and what to do next; `app/timesheet_review/`, migration 9c7d8e9f0a1b, `test_timesheet_workflow_4_5.py` |
| F05 | Attendance and overtime | PARTIAL: hard-coded 8 h, 8 h 45 m and overtime defaults | `attendance_policy/resolvers.py:61`; `risk/router.py:45`; `settings/router.py:43`; `reports/router.py:176` | ADAPT | 4.3 | M | AT05 | done (4.3): daily hours, overtime-after, workweek and grace are workspace settings; unset means no target; existing workspaces seeded by migration 7f4a5b6c8d9e; `work_hours_threshold` retired; early departure reported, never blocked |
| F06 | Scheduling | PARTIAL: schedules exist; no admin Schedule surface; publish and planned-vs-actual UNVERIFIED | `schedule/`; `schedule_policy/`; `MyScheduleTab.jsx` | ADAPT | 4.3, 5.4 | S | AT05; Schedule surface | partly: planned-vs-actual resolves each day's own roster entry (test_hours_policy_4_3); admin Schedule surface and publish flow remain for 5.4 |
| F07 | Leave | PARTIAL: fixed 15 days at 1.25/month; no effective dating or balance categories; comp-time unverifiable | `leave/router.py:78, 125-126, 2041-2068`; `leave/policy.py:289` | ADAPT; comp-time DISABLED | 4.4 | M | AT06 | done (4.4): entitlement, unit (days or hours), accrual (at year start or monthly), proration, carry-over cap and below-zero allowance are each workspace's own policy, stored as dated versions (`leave_policy_versions`; a request is judged by the version for its dates; edits take effect today or later); the catalogue carries types and rules only, a type with no entitlement is "Not set" and cannot be drawn; existing workspaces keep what they ran on (migration 8b6c7d8e9f0a); balances show earned, reserved, used and available with the calculation breakdown, from one ledger shared with the apply check and the admin list; apply and edit lock the employee's ledger; `test_leave_policy_4_4.py` |
| F08 | Projects and cost centers | ABSENT: no allocation-code model | none | BUILD (minimum), per the audit | **none assigned** (question for the owner) | S | Codes on records and in the export | open |
| F09 | Approvals and exceptions | PARTIAL: leave only; no timesheet approvals, return, reopen, revisions or self-approval guard | `leave/router.py:2742-2745` | BUILD | 4.5 | L | AT07 | done (4.5): draft, submitted, in review, then approved, returned or rejected; return, reject and reopen need a reason; every submission is a revision that keeps its decision, so a reopen starts the next revision and the old approval stays; approved and rejected weeks are locked (admin clock edits and time adjustments answer 409) until reopened; approval is refused if the recorded time changed after submission; reviewers are admin and HR for the workspace or a manager for the teams they head, never for their own timesheet or leave. Open: a correction batch linked to an export, once exports exist (5.3) |
| F10 | Evidence history | PARTIAL: Spec E fields missing; `audit_logs` unprotected | `database/models.py:790`; 12 append-only packages | ADAPT | 5.1, 5.2 | M | AT08 | in progress: 5.1 done (see R28); the single review surface is 5.2 |
| F11 | Reports | PARTIAL: no role checks; one cross-tenant report; input reports (X) | `reports/router.py:1672, 2132-2209`; `ReportsSection.jsx` | ADAPT + REMOVE (X) | 1.1, 2.2 | M | Tenant- and role-scoped spec reports | done (1.1, 2.2): tenant and role scope (1.1); keystroke-ranked `/reports/input-activity` removed (2.2) |
| F12 | External handoff | ABSENT (HRIS import fit UNVERIFIED) | `commercial/routers/admin.py:924-937` | BUILD | 5.3 | L | AT09 | open |
| F13 | Administration and billing | PARTIAL: hosted checkout is fine; inherited plans; trial conflict; `mark-paid-stub`; shadow-only entitlements | `billing/router.py:584, 1056`; `checkout.py:196, 225`; `commercial/enforcement.py:548-555` | ADAPT | 1.6, 2.4, 6.2 | M | AT13 | in progress: 1.6, 2.4 done |
| F14 | Screenshot capture | ADAPTED; two hosting checks open (see notes) | `desktop-tracker/main.js:2300-2380`; `tracking/router.py:966-1209`; `storage/service.py:34-42`; `settings/router.py:39-41` | ADAPT | 1.4, 1.8, 3.1–3.4, 3.7 | L | AT14, AT17, AT18 | in progress: default OFF (3.1); the agent fails closed and the upload drops whatever the policy switches off and refuses uploads on a break (3.3); a tray indicator of what is recorded and a worker pause (3.4); retention honours each workspace's window and legal holds, keeps a reference until the file is confirmed gone, removes old timelapse MP4s, and no cache may keep a copy (3.7). Open for the owner: backup expiry and encryption at rest are set at the storage host, not in the code |
| F15 | Playback | PARTIAL, **blocked** (R4, R5, R6, R30) | `ScreenshotsTab.jsx`; `TimelapseTab.jsx`; `screenshots/router.py` | ADAPT + REMOVE timelapse | 1.3, 1.5, 3.5 | M | AT15 | done: timelapse removed with the whole Time Playback tab (1.3); reviewer scope, admin-only delete and audit (1.5); the viewer is the Screenshots tab's one-worker day: workspace calendar days, the zone named, gaps and deleted stills marked, stills only (3.5) |
| F16 | Input activity | **BLOCKED** (R1–R3, R7, R11, R12, R18) | `main.js:244-392, 2066-2094`; `tracking/router.py`; `activity_windows` | ADAPT after REMOVE | 2.1–2.6, 3.6 | M | AT16; no raw-input access left in the client | in progress: default OFF, and dashboards label an unmeasured worker "Not measured" (3.1); the upload drops input the policy switches off (3.3); the Activity Log, Profile and My Schedule show "Not measured" and their APIs return null instead of zero (3.6); payload allow-list test `inputAggregatesOnly.test.js`; offline gaps no longer cut worked time (R18, 4.2) |

## 2. Excluded (X): must be unreachable

Exit for every row: the collector, route, job and permission are removed, the server denies the request, and a negative test proves that old-client payloads and direct API calls store nothing.

| ID | Excluded item | Evidence | Action | Task | Size | Exit status |
|---|---|---|---|---|---|---|
| X1 | Window titles | `main.js:2147-2243`; `tracking/router.py:254, 286-338, 1192-1193` | REMOVE | 2.1 | M | done (2.1): collector, columns and routes removed; migration `be1e3ea752ce` drops the columns |
| X2 | App names, app history, app sessions; WebSocket broadcast to the org | same, plus `activity_windows`, `app_sessions` | REMOVE | 2.1 | M | done (2.1): app names, `app_sessions`, `activity_windows.app_name` and the WebSocket app broadcasts removed |
| X3 | URL and tab history | `browser-tracker.js:124-196`; `browser-extension/`; `browser/router.py:121, 188-193, 232-262` | REMOVE | 2.1 | S | done (2.1): `browser-tracker.js`, `browser-extension/`, `/browser/*` and `browser_activities` removed |
| X4 | Productivity scores, rankings, input-based risk and fraud flags | `employees/router.py:4495-4512`; `intelligence/risk_engine.py:230-254`; `intelligence/router.py:75`; `tracking/router.py:1149-1209`; `reports/router.py:1672`; `AdminDashboard.jsx:1309-1319, 4146-4149, 4365` | REMOVE | 2.2 | M | done (2.2): risk engine and `/risk-users` routes, `/reports/input-activity`, `activities.productivity_score`, the keyboard+mouse display band (65% floor, jitter, rank spread) and the `/ai` productivity/distraction ratings removed; Active % is active / worked; test `test_no_scores_or_rankings_2_2.py`. Missed in 2.2 and removed after: the work-evidence integrity score (`/api/wec/integrity-scores`, `/api/wec/compute-integrity`), which flagged "idle spoofing" (active with zero input), break counts, gaps and time inflation; table dropped by `4c1d2e3f5a6b` |
| X5 | App productivity classification (`app_review`) | `app/app_review/` (793 lines) | REMOVE | 2.1, 2.2 | S | done (2.1): `app/app_review/`, `app_categories`, `domain_categories` and the productivity buckets removed |
| X6 | Video (timelapse MP4) | `screenshots/service.py:152-253`; `screenshots/router.py:227-257`; `TimelapseTab.jsx` | REMOVE | 1.3 | M | done (1.3): service, 3 routes, Time Playback tab, imageio/imageio-ffmpeg/numpy; `test_timelapse_removed.py` |
| X7 | GPS (POW `work_records` latitude/longitude) | `proof_of_work/wec_routes.py:33, 49` | REMOVE (whole POW module) | 1.2 | M | done (1.2) |
| X8 | IP geolocation (`/detect-language`, `/reports/login-ip`, `ip-api.com`) | `backend/main.py:1386`; `reports/router.py` | REMOVE | 2.3 | S | done (2.3): `/detect-language` removed (the frontend reads the browser language); `/reports/login-ip` lists sign-in IPs only, no lookup; test `test_no_ip_geolocation_2_3.py` |
| X9 | Webcam and microphone | no collector; no deny handler in the agent (`main.js:1146-1148`) | BUILD deny handler | 1.8 | S | done (1.8): permission allowlist denies camera, microphone, location |
| X10 | Raw keystroke content | not stored; key code read only to skip modifier keys (`main.js:382`) | confirm in the F16 grep | 3.6 | S | done (3.6): the key code is only compared, never sent or logged (`inputAggregatesOnly.test.js`); an upload carrying extra key or position fields stores and logs none of it (`test_not_measured_3_6.py`) |
| X11 | Cursor coordinates | not stored; in memory only, to count moves (`main.js:2066-2094`) | confirm in the F16 grep | 3.6 | S | done (3.6): positions are only compared to count moves, never sent or logged (`inputAggregatesOnly.test.js`) |
| X12 | Clipboard | none found; one match in `OtpInput.jsx` UNVERIFIED | confirm | 2.6 | S | done (2.6): confirmed nothing reads the clipboard. The agent has no Electron clipboard module and grants web content only `clipboard-sanitized-write`; the web app only writes (copy buttons); `OtpInput.jsx` reads only the text pasted into the code field, digits only, never stored or sent beyond the code. Test `test_no_clipboard_2_6.py` |
| X13 | Covert capture (hidden auto-launch, server-driven capture start) | `main.js:723` | REMOVE or make visible | 1.8 | S | done (1.8): hidden auto-launch removed; every capture start notifies and shows in the tray |

## 3. Deferred (D) and module decisions

| ID | Item | Evidence | Action (owner decision in bold) | Task | Size remove / dormant | Exit status |
|---|---|---|---|---|---|---|
| D1 | Payroll calculation and payslips; worker Estimate and Payslips tabs | `payroll/router.py:56-57`; `Dashboard.jsx:6848-6850`; `PayrollCalculatorModule.jsx` | DENY-DORMANT; hide | 6.1, 5.4 | M / S | open |
| D2 | Offboarding (22 tables, created at startup) | `app/offboarding/`; `backend/main.py:550` | DENY-DORMANT | 6.1 | L / S | open |
| D3 | SSO (Google routes; no UI button) | `auth/sso.py:275-412` | DENY-DORMANT | 6.1 | S / S | open |
| D4 | SCIM | mentioned only; no routes | nothing to remove | 6.1 | — | open |
| D5 | Multi-region | not implemented; a data-residency request flag (`commercial/routing.py:120`) and a display value (`org/router.py:36`) | confirm, deny if reachable | 6.1 | S | open |
| D6 | Report designer | not implemented; `/reports/custom` (`reports/router.py:1043`) is a fixed date-range breakdown | confirm | 6.1 | S | open |
| D7 | Generative AI summary (`intelligence/summarizer.py`, `ai` router, ai-summary tab) | `intelligence/summarizer.py:7, 35-37` | DENY-DORMANT; no external call unless enabled | 2.5 | M / S | done (2.5): capability `ai.summary` is in `manifests.DORMANT` (denied on every plan, refused by the server gate, hidden in the projection); the `/ai` router requires it; the worker Daily Summary tab shows only on an explicit SHOW; the external summarizer call was removed in 2.1; test `test_ai_summary_dormant_2_5.py` |
| D8 | Comp-time | `leave/router.py:2041-2068, 2147` | **DISABLED** behind the feature policy | 4.4 | S | done (4.4): capability `leave.comp_time` is in `manifests.DORMANT`; earned types are hidden from `/leave/types` and the balance, and apply, edit and the worked-date evidence route answer 403 |
| D9 | Disconnect auto-close (15 min, on by default) | `attendance_policy/resolvers.py:98-119`; `employees/router.py:3166-3215` | **REPLACED** by an exception flag | 4.2 | M | done (4.2): the auto-close and its `disconnect_detection_enabled` setting are removed; the team view flags a clocked-in worker whose agent is silent past `disconnect_grace_minutes` ("Agent offline since HH:MM") and the time keeps counting |
| D10 | Proof-of-work (POW) module | `proof_of_work/`; `wec_routes.py:33-95` | **REMOVE entirely** | 1.2 | M | done (1.2): module, routes, models; tables dropped by `6fd9e3af1e44`; `test_pow_removed.py`. POW wording left in Kairos `knowledge.json:647-659` (6.3) and the My Data notice (3.2) |
| D11 | Kairos chatbot (rule-based) | `kairos/__init__.py:5`; `knowledge.json:653-659, 1655` | **KEEP**; correct its claims | 6.3 | S | open |

## 4. Risks R1–R37

| ID | Sev | Finding | Evidence | Task | Status |
|---|---|---|---|---|---|
| R1 | crit | Window titles and app names collected and exposed | `main.js:2147-2243`; `tracking/router.py:254, 286-338, 1192` | 2.1 | done (2.1) |
| R2 | crit | URL history: tracker, extension, `/browser/*`, org-wide visibility | `browser-tracker.js:124-196`; `browser/router.py:121, 232-262` | 2.1 | done (2.1) |
| R3 | crit | Scores, rank-based Active %, input-based risk/fraud flags | `employees/router.py:4495-4512`; `risk_engine.py:230-254`; `intelligence/router.py:75` | 2.2 | done (2.2) |
| R4 | crit | Timelapse video plus cross-tenant read/delete | `screenshots/service.py:152-253`; `router.py:227-257` | 1.3 | done (1.3) |
| R5 | crit | Public screenshot bucket and unauthenticated `/uploads` | `storage/service.py:34-42`; `backend/main.py:2680-2693` | 1.4 | done (1.4) |
| R6 | crit | Any member can list, view and delete all screenshots; unaudited | `screenshots/router.py:48-175` | 1.5 | done (1.5): reviewer scope, admin-only delete, every list/view/delete audited, worker dashboard uses `/api/screenshots/mine` |
| R7 | crit | Capture and input ON by default; client fails open | `settings/router.py:39-51`; `main.js:175, 551-561` | 3.1, 3.3 | done: defaults OFF (3.1) for `screenshot_enabled`, `track_keyboard`, `track_mouse`, on the server and in the agent (start and logout); the agent sends input counts without an image when only input is on and nothing when both are off; Active % reads "Not measured" for workers without input measurement and they get no idle alerts; test `test_default_off_3_1.py`, `defaultOff.test.js`. Fail closed (3.3): when the agent cannot read its settings (HTTP error, network or parse error) screenshots and input go off until the next successful fetch, and a missing setting counts as off; test `defaultOff.test.js` (fail closed). |
| R8 | crit | Upload ignores capture policy and break state | `tracking/router.py:966-1179` | 3.3 | done (3.3): the upload resolves the worker's effective settings and drops what they switch off before anything is stored or quarantined (image; mouse counts; key counts; OS active/idle time when both input switches are off); with everything off nothing is stored; on a break the upload is refused like off the clock; with input off the row is neither flagged idle nor scored, and no Active % is broadcast. Test `test_upload_policy_3_3.py` |
| R9 | crit | POW cross-tenant reads; GPS accepted | `wec_routes.py:33-95` | 1.2 | done (1.2) |
| R10 | crit | `/reports/break-governance` returns all tenants | `reports/router.py:2132-2209` | 1.1 | done (1.1): org filter on the user query |
| R11 | high | Off-clock and anonymous telemetry accepted | `backend/main.py:1538-1552`; `tracking/router.py:279-305` | 1.7 | done (1.7): `/api/track` removed; every ingest route needs an open clock session |
| R12 | high | Capability gates run in shadow mode only | `commercial/enforcement.py:548-555`; `AdminDashboard.jsx:7162` | 2.4 | done (2.4): `_gate_capability` refuses excluded (`GLOBALLY_DENIED`) and unknown capability keys with 403 before the rollout switches and the kill-switch; an enterprise override can no longer grant an excluded capability; plan gating stays behind the rollout; the Apps History tab was removed in 2.1; D modules join the same check in 2.5 and 6.1; test `test_central_deny_2_4.py` |
| R13 | high | IP geolocation over HTTP | `backend/main.py:1386` | 2.3 | done (2.3) |
| R14 | high | Hidden auto-launch plus server-driven capture start | `main.js:723` | 1.8, 3.4 | done: start-at-login toggle, off by default; visible start (1.8); tray indicator and worker pause (3.4) |
| R15 | high | Notice hard-coded and false; privacy toggles never saved | `my_data/router.py:89-137`; `MyDataModule.jsx:828-850` | 3.2 | done (3.2): What's Recorded is built from the worker's effective settings and the workspace retention setting; Location row removed; a failed load shows an error instead of an invented notice; the four privacy toggles that saved nothing are removed. Tests: `test_notice_3_2.py`, `myDataNotice.test.jsx` |
| R16 | high | No capture indicator or pause control | `main.js:1628-1741` | 3.4 | done (3.4): the tray line "Recording: …" and its tooltip say exactly what is recorded now (work time; keyboard and mouse activity counts; screenshots; or nothing), and refresh after every settings fetch; the misleading "Capture: ON" is gone. "Pause screenshots and activity" / "Resume" in the tray: while paused no screenshot is taken, no input is counted or sent and the cursor is not read; work time continues; cleared on logout. The server is not told about a pause: playback shows the gap (3.5). Test `captureIndicator.test.js` |
| R17 | high | Retention ignores legal hold, caches, MP4s | `backend/main.py:168-330` | 3.7 | done (3.7): one purge (`storage/retention.py`) for the nightly task and the admin route; skips workspace, worker and offboarding-case holds and deletes nothing if the holds cannot be read; clears a row's file and thumbnail only once storage confirms the file is gone; an admin delete keeps the row until then; timelapse MP4s follow the same window and holds; images are stored and served `private, no-store`; logs carry counts only; test `test_retention_3_7.py` |
| R18 | high | Missing activity cuts time: 15-min disconnect auto-close; offline gaps deducted | `resolvers.py:118-119`; `employees/router.py:3166-3215`; `_worked.py:7-20` | 4.2 | done (4.2): no disconnect auto-close; offline gaps recorded, capped and shown but not deducted in `_worked.py`, clock-out, `/me` or the day summary; `test_missing_punch_4_2.py` |
| R19 | high | Invented clock-outs for forgotten sessions | `employees/router.py:3044-3090` | 4.2 | done (4.2): the end-of-day close is removed. A session open from an earlier local day gets a MISSING PUNCH flag (`clock_sessions.clock_out_missing`): no clock-out is written, it stops being the worker's open session (the one-open-session index skips it, so the next clock-in works), it counts zero and reports show "No clock-out" until an admin sets the real time; the work ledger reads it as a missing clock-out (§24.6). A worker whose agent still reports (night shift) is left open. Sessions closed at midnight before 4.2 are flagged by migration `6e3f4a5b7c8d` and keep that instant |
| R20 | high | One-active-session race | `employees/router.py:1500-1507`; `models.py:191-193` | 4.1 | done (4.1): partial unique index `uq_clock_sessions_one_open` (one open session per worker); a clock-in that loses the race returns "Already clocked in"; an admin adjustment that would open a second session gets 409; the migration stops if duplicates exist instead of inventing a clock-out; test `test_time_contract_4_1.py` |
| R21 | high | No-org admin sees all tenants; checkout `mark-paid-stub` | `auth/service.py:511`; `checkout.py:225` | 1.6 | done (1.6) |
| R22 | high | No MFA; standing super-admin access via tenant APIs | `auth/service.py:1038`; `leave/router.py:3024` | 5.5 | open |
| R23 | high | No media permission handler in the agent | `main.js:1146-1148` | 1.8 | done (1.8) |
| R24 | med | Hard-coded 8 h / 8 h 45 m / 15 days at 1.25 per month | `resolvers.py:61`; `risk/router.py:45`; `leave/router.py:78, 125` | 4.3, 4.4 | done: hours in 4.3; the 15 days at 1.25 a month removed in 4.4 (now workspace policy versions) |
| R25 | med | Comp-time unverifiable | `leave/router.py:2041-2068` | 4.4 | done (4.4): comp-time stays dormant (D8) until a claim can be linked to a verified work date with one claim per date and a worked-time cap |
| R26 | med | No timesheet approval workflow; no self-approval guard | `leave/router.py:2742` | 4.5 | done (4.5): timesheet workflow built (F04, F09); nobody approves their own timesheet or decides their own leave |
| R27 | med | No timezone/local-date columns; no idempotency keys | `models.py:160-194`; `employees/router.py:1511` | 4.1 | done (4.1): sessions record the workspace zone, local work date and the device's clock-in/out times (evidence only); clock-in and clock-out honour an `Idempotency-Key`, which the web client's retry helper sends once per action and reuses on retry |
| R28 | med | Audit log lacks Spec E fields and DB protection | `models.py:790` | 5.1 | done (5.1): `audit_logs` gains actor role and scope at the time, source channel and reference, received and captured time, workspace local date and timezone (filled at flush by `app/audit_evidence.py` for every row), plus record and previous version, delta, reason, outcome and policy (passed by the timesheet, leave, time-adjustment, admin clock, waiting-period, retention and suspend/restore routes). History is append-only: a flush that edits or deletes an audit row raises, and in PostgreSQL a trigger refuses UPDATE, DELETE and TRUNCATE except a foreign key set to NULL (user or workspace deletion) and a workspace purge (`allow_audit_purge`, transaction-local). Help tickets no longer rewrite their row; status comes from later events. Routes that committed before auditing now commit once (seven billing routes, leave waiting period, early clock-out); a test fails if a new one appears. The timeline, CSV export (now with a SHA-256 checksum) and `/api/audit-logs` (now admin/HR only; the work-evidence reads `/api/evidence`, `/api/wec/audit-trail` and `/api/wec/verify-chain` now show other workers only to admin and HR) read one projection, so they agree on actor, role, version, policy and decision (AT08). Rows written before 5.1 keep these fields empty. Tests `test_audit_evidence_5_1.py`, `auditDecisionColumn.test.jsx` |
| R29 | med | Monitoring policy-admin and viewing not separate; navigation not to spec | `settings/router.py:266`; `AdminSidebar.jsx` | 5.4 | open |
| R30 | med | Playback times hard-coded IST; no gap markers | `ScreenshotsTab.jsx:231, 277` | 3.5 | done (3.5): times were already on the workspace clock (`fmtTimeIST` is an alias of `lib/orgTime.fmtTime`), and the zone is now named in the toolbar; `?date=` is the workspace's calendar day on the server (`local_day_bounds`) and in both screenshot views (admin and worker), which used UTC dates; one worker's day marks gaps ("No screenshots from … to …") and deleted stills (read from the delete audit by `GET /api/screenshots/deleted`, reviewer scope applies); the list holds stills only. Tests `test_playback_3_5.py`, `playbackMarkers.test.js`, `screenshotsPlayback.test.jsx` |
| R31 | med | Accessibility gaps | grep counts (audit Section 10) | 6.4 | open |
| R32 | high | Inherited pricing ($8/$15/$25) and 14-vs-30-day trial conflict | `alembic/versions/c7e4b1a93f52…:7-9`; `billing/trial.py:58`; `commercial/constants.py:12` | 6.2 | open |
| R33 | med | AI summary calls an external LLM | `intelligence/summarizer.py:7, 35-37` | 2.5 | done (2.5): the external summarizer call was removed in 2.1; `/ai/summary` builds its text locally and is now dormant (D7); a test fails if an LLM endpoint or key appears in `app/` |
| R34 | med | Unbacked "immutable" / "tamper-evident" copy | `BillingModule.jsx:1984`; `PayrollCalculatorModule.jsx:1138, 1923`; `billing/service.py:296, 302`; `commercial/manifests.py:173`; `knowledge.json:653-659` | 5.1, 6.3 | in progress: 5.1 reworded every listed item plus the audit-log claims in `SecurityCenter.jsx`, `WorkspaceSettingsTabs.jsx` (also a false "requires MFA re-authentication"), `SuperAdmin.jsx` and the Kairos access-history answer; copy now says what is true (the audit log is append-only; billing events are recorded, not immutable). Open for 6.3: offboarding `CaseDetail.jsx` hash-chain wording (deferred module), the "Immutable" residency pill in `WorkspaceProfileTab.jsx`, code comments, and the live `billing_plans` rows, which keep their old descriptions until the 6.2 catalogue replaces them (seed text is applied to new installs only) |
| R35 | med | Tokens have no issuer/audience claims | `auth/service.py:164, 197` | 5.6 | open |
| R36 | — | Unsigned desktop builds; placeholder update URL | `desktop-tracker/package.json:104-106` | NOT CODE | open |
| R37 | low | Licenses to review: psycopg2-binary (LGPL), text-unidecode (GPL/Artistic), 12 MPL-2.0, one "(MIT OR GPL-3.0-or-later)" | venv `METADATA`; `package-lock.json` files | 6.5 | open |

## 5. Forbidden collectors (AT02 checklist)

| Data | Stored in | Collector | Direct API reachable at baseline | Task | Status |
|---|---|---|---|---|---|
| Window titles | `live_statuses`, `app_sessions`, `activities` | `main.js:2147-2243`; `tracking/router.py:254, 286-338, 1192-1193` | Yes: `POST /tracking/sync` (no open-session check, `:279-305`) and `/tracking/screenshot`; on by default via `track_apps` | 2.1 | done (2.1): nothing left to store them; AT02 test `test_no_app_or_url_history_2_1.py` |
| App names / app history | as above, plus `activity_windows`; broadcast to the org over WebSocket | same | Yes (same routes) | 2.1 | done (2.1) |
| URL / tab history | `browser_activities`, `live_statuses` | `browser-tracker.js:124-196`; `browser-extension/`; `browser/router.py:121` | Yes: `/browser/heartbeat` and `/browser/event` need no session (`:188-193`); `/browser/history` readable by any org member (`:232-262`) | 2.1 | done (2.1) |
| Legacy telemetry | `activities` | `backend/main.py:1538-1552, 1606-1665` | Yes: `/api/track` accepts off-clock and anonymous data | 1.7 | done (1.7): route and its optional-auth helper removed |
| Key/click counts (allowed as aggregates) | `activities`, `activity_windows`, `browser_activities` | `main.js:244-385` | Yes (counts only); also via `/browser/heartbeat` and `/browser/event` whatever `screenshot_enabled` says | 2.1, 3.3, 3.6 | done: `/browser/*` path gone (2.1); counts follow `track_mouse` / `track_keyboard`, not `screenshot_enabled` (3.3); unmeasured shows "Not measured" (3.6) |
| Cursor coordinates | not stored | in memory only (`main.js:2066-2094`) | No | 3.6 | done (3.6): confirmed by test |
| Raw key content | not stored | key code read only to skip modifiers (`main.js:382`) | No | 3.6 | done (3.6): confirmed by test |
| Clipboard | none found | — | UNVERIFIED (`OtpInput.jsx`) | 2.6 | open |
| GPS | `work_records` latitude/longitude | `proof_of_work/wec_routes.py:33, 49` | Yes, for any authenticated user | 1.2 | done (1.2): table dropped; `/pow/*` unrouted |
| IP geolocation | none (lookup only) | `backend/main.py:1386` | Yes: `/detect-language` (no login, cleartext `http://ip-api.com`); `/reports/login-ip` (`ip-api.com/batch`) | 2.3 | done (2.3): no geolocation call left |
| Webcam / microphone | none | none | No, but no Electron permission handler denies them (`main.js:1146-1148`) | 1.8 | done (1.8) |
| Scores / rankings | `activity_windows` scores; `activities.productivity_score` | `employees/router.py:4495-4512`; `risk_engine.py:230-254`; `tracking/router.py:1149-1209` | Yes: `/api/intelligence/risk-users` for any employee (`intelligence/router.py:75`); input report open to any org member (`reports/router.py:1672`) | 2.2 | done (2.2): no score column or route left; Active % is the plain ratio |

## 6. Caller-controlled IDs and skipped tenant checks (AT10 checklist)

Task 1.9 adds every further endpoint it finds. `backend/tests/test_tenant_sweep_1_9.py` probes every GET route that takes a user or organization id (cross-tenant and same-tenant) and every platform route, computed from the app at test time.

| Endpoint | Problem | Evidence | Severity | Task | Status |
|---|---|---|---|---|---|
| `/pow/records`, record by ID, validate, dashboard | Readable across tenants by sequential `user_id` | `wec_routes.py:75, 95` | high | 1.2 | done (1.2) |
| Timelapse stream and delete | Any tenant's file by predictable filename | `screenshots/router.py:227-257` | crit | 1.3 | done (1.3): routes removed |
| `/reports/break-governance` | Returns every tenant's workers' names, emails and break rows; no `/reports` route checks a role | `reports/router.py:2132-2158, 2194-2209` | crit | 1.1 | done (1.1): org filter; admin/HR check on the whole router; `test_reports_scope_at10.py` |
| Screenshot image | Skips the org check for rows with no organization (such rows can exist) | `screenshots/router.py:109`; `tracking/router.py:293, 298`; `create_admin.py:106` | med | 1.4 | done (1.4): exemption removed; no-org uploads refused; migration `dcf913270bb8` deletes such rows |
| Any API, when the admin has no org | All-tenant payroll and fraud data | `auth/service.py:511` | high | 1.6 | done (1.6): a revoked super admin becomes `employee`; `create_admin.py` creates no org-less admin |
| Commercial checkout | Accepts an org ID from the request body | `checkout.py:196` | med | 1.6 | done (1.6): org from the session; a body naming another org or workspace gets 403; `GET /quote/{id}` scoped too |
| `mark-paid-stub` | Activates a subscription without payment | `checkout.py:225` | high | 1.6 | done (1.6): route removed |
| Super-admin via tenant APIs | Standing access to customer data | `leave/router.py:3024` | high | 5.5 | open |
| `/clock-in/{user_id}` | Caller-supplied `user_id`; dead, unmounted code | `timesheets/time_tracking.py:35`; `clock_session_boundary/__init__.py:10` | — | 1.9 | done (1.9): `app/timesheets/` deleted |
| `GET /api/activity-log/timeline`, `/summary` (found in 1.9) | An admin's `user_id` reached any tenant's worker | `activity_log/router.py:224-231` | high | 1.9 | done (1.9) |
| `DELETE /org/teams/{team_id}` (found in 1.9) | Cleared `User.team` for every user with that team name in every tenant | `org/router.py:921` | high | 1.9 | done (1.9) |
| `POST /org/teams`, `PUT /org/teams/{team_id}` (found in 1.9) | `head_user_id` from the body, any user | `org/router.py:849, 899-900` | med | 1.9 | done (1.9) |
| `POST /payroll/configs`, `DELETE /payroll/configs/{user_id}` (found in 1.9) | Org check skipped for rows with no organization | `payroll/router.py:296, 321` | low | 1.9 | done (1.9) |
| `POST /api/offboarding/revoke-access`, `POST /api/offboarding/cases` (found in 1.9) | A bare `worker_id` deactivated and revoked any user in any tenant | `offboarding/services.py:307-329, 730-740` | crit | 1.9 | done (1.9): worker must belong to the caller's organization |
| `GET /api/activities`, `/api/app-history`, `/api/app-analytics` (found in 1.9) | Any member read a colleague's (or, with no `user_id`, the whole organization's) app names and window titles | `backend/main.py:1522, 1563, 1654` | high | 1.9 | done (1.9); routes removed in 2.1 |
| `GET /api/productivity-insights` (found in 1.9) | Tenant-scoped, but any member reads every colleague's productivity | `backend/main.py:2091` | med | 2.2 | done (2.1): route removed with the app classification it read |
| `PUT /employees/{emp_id}` (found in 1.5) | Any member could edit any colleague in the organization: team, name, department, `is_active` | `employees/router.py:722-756` | high | 1.5 | done (1.5): admin/HR only |

## 7. Public screenshot URLs and bucket settings

| Item | Evidence | Task | Status |
|---|---|---|---|
| Screenshots bucket is `public=True`; public buckets get public URLs | `storage/service.py:34-42, 219-230` | 1.4 | done (1.4): `public=False`; 60 s signed URL used server-side only |
| `/uploads/{filename}` has no auth and redirects to the public bucket | `backend/main.py:2680-2682` | 1.4 | done (1.4): route removed |
| Public static mount of uploads in local-storage mode | `backend/main.py:2692` | 1.4 | done (1.4): mount removed |
| Timelapse files have predictable names (`timelapse_{org}_{user}_{date}.mp4`) | `screenshots/service.py` | 1.3 | done (1.3): nothing writes them |

## 8. Audit sections left PARTIAL, closed inside Phase 7

| Audit section | Missing piece | Task | Status |
|---|---|---|---|
| 7 Exclude/defer sweep | Route-by-route list of the deferred modules | 6.1 | open |
| 9 Evidence model | Same-transaction audit writes; what the existing hashes cover | 5.1 | done (5.1): most audit rows already committed with their change; the exceptions were seven billing routes (`write_audit` committed separately), help ticket reopen/escalate, the leave waiting period and the early clock-out record, all fixed. The existing SHA-256 uses are content digests for idempotent replay (alert, break classification, break treatment), idempotency keys (Stripe checkout, commercial), privacy hashes (user agent, IP), token storage (email verification), a cache key and an A/B bucket; none covers `audit_logs`, so no tamper-evidence claim is backed. Audit exports now carry a SHA-256 checksum |
| 11 Copy and claims | The 9 doc files with claims, itemised | 6.3 | open |
| 12 Independence and security | Per-package license inventory | 6.5 | open |
