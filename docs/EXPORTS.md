# Exports inventory

Every file a user can download from Temveris, where it is built, and what was
checked on the local stack (`local.ini`, demo data, 2026-12-05).

## Built on the server

| Download | Endpoint | Who | File name | Checked |
|---|---|---|---|---|
| Billing audit (CSV) | `GET /api/admin/billing/audit/export` | admin | `billing-audit.csv` | 200, parses, header `timestamp, actor, action, summary, ip` |
| Billing statement (CSV) | `GET /api/admin/billing/statement` | admin | `billing-statement.csv` | 200, parses, header `invoice_number, period_start, …` |
| Workspace audit log (CSV) | `GET /api/workspace/audit/export?reason=…` | admin | `audit-log-<timestamp>.csv` | 200, parses, 20 rows |
| Security evidence (CSV) | `GET /api/workspace/security-center/export` | admin | `security-evidence-<date>.csv` | 200, parses |
| Invoice (PDF) | `GET /api/admin/billing/invoices/{id}/pdf` | admin | per invoice | Not run: the stub provider issues no invoices |
| My data export (PDF, JSON or CSV) | `POST /my-data/exports` | any worker | queued, then listed in history | 202 queued for csv and json |
| Payroll run export | `POST /payroll/runs/{id}/export` | finance/admin | per run | Not run: no payroll run in the demo data. `GET /payroll/exports` returns 200 |

## Built in the browser from report data

| Screen | Formats | File name pattern | Data endpoint (all 200 for admin) |
|---|---|---|---|
| Reporting | CSV | `daily_attendance_*`, `monthly_inout_*`, `late_clockin_*`, `overtime_*`, `custom_report_*`, `new_joiners_*`, `work_activity_*`, `input_activity_*`, `access_location_report` | `/reports/*` (18 endpoints) |
| Reporting | XLSX | `attendance_<date>`, `monthly_attendance_<month>`, `employee_directory_<date>` | `/reports/*` |
| Attendance & Timesheets | CSV, XLSX | `timesheet_<date>.csv`, `attendance_muster_<month>.xlsx` | timesheets |
| Leave Summary | XLSX | `leave-summary-<date>.xlsx` | leave |
| Employee timesheet | CSV | `timesheet_<name>_<date>.csv` | timesheets |
| My Data access log | CSV | `my-data-access-log-<date>.csv` | my-data |
| Payroll calculator | CSV | `payroll-run-<id>.csv` | payroll |

None of these contains a product name. No 'zoiko' appeared in any export or
report response.

## Spreadsheet formula injection (fixed)

A cell that starts with `=`, `+`, `-` or `@` runs as a formula when the file
is opened in Excel or Sheets. Every CSV writer now goes through one helper
that prefixes such cells with `'`, so they open as text. Plain numbers such as
`-12.50` are left alone.

- Server: `backend/app/csv_safe.py` (billing audit, billing statement,
  workspace audit log, security evidence).
- Browser: `frontend/src/utils/csv.js` (Reporting, My Data, Payroll,
  Attendance & Timesheets, the worker timesheet).

XLSX files are not affected: SheetJS `aoa_to_sheet` stores strings as text.
