"""LOCAL-ONLY synthetic demo data for walking through the app.

    cd backend
    venv/Scripts/python scripts/seed_local_demo.py        (Windows)
    venv/bin/python scripts/seed_local_demo.py            (macOS / Linux)

Refuses to run unless DATABASE_URL (environment, else the repo-root .env) points at
localhost or 127.0.0.1, and refuses when APP_ENV is production. Creates one
demo organization and nothing outside it:

* users for each role: tenant admin, HR, manager, finance, five workers
  (all @temveris.example; one shared throwaway password, SEED_DEMO_PASSWORD
  or the default below)
* two teams (the manager heads Team A) and a default Mon-Fri work pattern
* 14 days of clock sessions with lunch and short breaks, plus their
  clock-in/clock-out boundary events
* leave requests (submitted, approved, rejected), three holidays and two
  correction requests

It creates no screenshots, no app/URL/browser history and no other collector
data. Running it twice does nothing the second time.
"""
from __future__ import annotations

import os
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(BACKEND.parent / ".env")  # repo-root .env

ORG_NAME = "Demo Organization"
TZ_NAME = "Asia/Kolkata"
DEFAULT_PASSWORD = "Demo#Local2026"
DOMAIN = "temveris.example"


def _refuse_unless_local() -> None:
    url = os.getenv("DATABASE_URL", "")
    host = (urlparse(url).hostname or "").lower()
    if host not in ("localhost", "127.0.0.1"):
        sys.exit(f"[REFUSED] DATABASE_URL host is {host or 'missing'!r}; this seeder only "
                 "runs against localhost or 127.0.0.1.")
    if os.getenv("APP_ENV", "").lower() == "production":
        sys.exit("[REFUSED] APP_ENV is production.")


def main() -> None:
    _refuse_unless_local()

    # Imported only after the host check: database.database connects on import.
    from app.auth.service import hash_password
    from app.clock_session_boundary import (
        BOUNDARY_CLOCK_IN, BOUNDARY_CLOCK_OUT, Provenance,
        actor_label_for_user, append_boundary_event,
    )
    from database import models
    from database.database import SessionLocal

    db = SessionLocal()
    try:
        if db.query(models.Organization).filter_by(name=ORG_NAME).first():
            print(f"[SKIP] {ORG_NAME!r} already exists; nothing changed.")
            return

        password = hash_password(os.getenv("SEED_DEMO_PASSWORD", DEFAULT_PASSWORD))
        tz = ZoneInfo(TZ_NAME)

        def user(key, name, role, team=None, designation=None, org_id=None):
            u = models.User(
                name=name, email=f"{key}@{DOMAIN}", password=password, role=role,
                is_active=True, is_invited=False, is_password_set=True,
                organization_id=org_id, team=team, department="Demo Department",
                designation=designation or name, employment_type="full_time",
                # Over a year back, so paid leave (eligible after 6 months) can be requested.
                official_start_date=datetime.now(timezone.utc) - timedelta(days=400),
            )
            db.add(u)
            return u

        # The organization goes through the same provisioning the super-admin
        # console uses (settings, leave policies, commercial record), adopting
        # the demo admin as its first admin.
        from app.org.provisioning_service import CREATED_VIA_SUPER_ADMIN, provision_tenant
        admin = user("demo.admin", "Demo Admin", "admin")
        db.flush()
        org = provision_tenant(
            db, org_name=ORG_NAME, admin_email=admin.email, admin_name=admin.name,
            created_via=CREATED_VIA_SUPER_ADMIN, existing_admin_user=admin,
            country="IN", timezone_name=TZ_NAME, currency="INR", company_name=ORG_NAME,
            seed_leave_policies=True, create_commercial_org=True, commercial_state="active",
            extra_audit_payload={"provisioned_by": "scripts/seed_local_demo.py"},
        ).organization
        admin.is_invited, admin.is_password_set = False, True

        # What a self-serve signup ends with: a trial subscription on the stub
        # billing provider, and an owner whose email address is verified.
        # Without them the entitlement resolver locks every feature.
        import hashlib
        from app.commercial import constants as cconst, ids as cids
        from app.commercial.models import (
            CommercialOrganization, CommercialSubscription, EmailVerificationToken,
        )
        corg = db.query(CommercialOrganization).filter_by(operational_org_id=org.id).one()
        corg.owner_user_id = admin.id
        now = datetime.now(timezone.utc)
        db.add(CommercialSubscription(
            id=cids.subscription_id(), organization_id=corg.id, plan_code="verified",
            billing_cycle="monthly", seat_count=10, state="trial_active", trial_started_at=now,
            trial_ends_at=now + timedelta(days=cconst.TRIAL_LENGTH_DAYS), provider="stub",
        ))
        db.add(EmailVerificationToken(
            user_id=admin.id, organization_id=corg.id,
            token_hash=hashlib.sha256(f"seed-demo-{admin.id}".encode()).hexdigest(),
            expires_at=now + timedelta(days=1), consumed_at=now,
        ))

        def user_in_org(*a, **kw):
            return user(*a, org_id=org.id, **kw)

        hr = user_in_org("demo.hr", "Demo HR", "hr")
        manager = user_in_org("demo.manager", "Demo Manager", "manager", team="Demo Team A")
        finance = user_in_org("demo.finance", "Demo Finance", "payroll_finance_admin")
        workers = [user_in_org(f"demo.worker{i}", f"Demo Worker {i}", "employee",
                        team="Demo Team A" if i <= 3 else "Demo Team B",
                        designation="Demo Analyst") for i in range(1, 6)]
        db.flush()

        db.add_all([
            models.Team(organization_id=org.id, name="Demo Team A", head_user_id=manager.id),
            models.Team(organization_id=org.id, name="Demo Team B"),
        ])
        db.add(models.Shift(
            organization_id=org.id, name="Demo Standard Day", start_time="09:00",
            end_time="17:30", days_of_week=[0, 1, 2, 3, 4], expected_work_seconds=8 * 3600,
            is_default=True, is_active=True, created_by=admin.id,
        ))

        # 14 past days, weekdays only, never today.
        today = datetime.now(tz).date()
        days = [today - timedelta(days=n) for n in range(1, 15)]
        days = [d for d in days if d.weekday() < 5]

        def at(d: date, hh: int, mm: int) -> datetime:
            return datetime.combine(d, time(hh, mm), tzinfo=tz).astimezone(timezone.utc)

        sessions = 0
        for i, w in enumerate(workers):
            label = actor_label_for_user(w)
            for d in days:
                start = at(d, 9, 0) + timedelta(minutes=3 * i)
                end = at(d, 17, 30) + timedelta(minutes=5 * i)
                breaks = [(at(d, 13, 0), at(d, 13, 30), "lunch"), (at(d, 15, 30), at(d, 15, 45), "break")]
                break_secs = sum(int((b - a).total_seconds()) for a, b, _ in breaks)
                s = models.ClockSession(
                    user_id=w.id, organization_id=org.id, clock_in_time=start, clock_out_time=end,
                    break_seconds=break_secs,
                    total_seconds=int((end - start).total_seconds()) - break_secs,
                    is_active=False,
                )
                db.add(s)
                db.flush()
                for a, b, kind in breaks:
                    db.add(models.BreakSession(
                        user_id=w.id, session_id=s.id, organization_id=org.id, break_start=a,
                        break_end=b, break_seconds=int((b - a).total_seconds()), is_active=False,
                        break_type=kind, status="ended",
                    ))
                append_boundary_event(db, session_id=s.id, user_id=w.id, boundary=BOUNDARY_CLOCK_IN,
                                      boundary_at=start, provenance=Provenance.WORKER, actor_label=label)
                append_boundary_event(db, session_id=s.id, user_id=w.id, boundary=BOUNDARY_CLOCK_OUT,
                                      boundary_at=end, provenance=Provenance.WORKER, actor_label=label)
                sessions += 1

        def leave(w, kind, start_in_days, length, status, reviewer=None, comment=None):
            start = datetime.combine(today + timedelta(days=start_in_days), time(0, 0))
            db.add(models.LeaveRequest(
                user_id=w.id, organization_id=org.id, leave_type=kind, from_date=start,
                to_date=start + timedelta(days=length - 1), description=f"Demo {kind.lower()} request",
                reason=f"Demo {kind.lower()} request", status=status,
                reviewed_by_id=reviewer.id if reviewer else None,
                reviewed_at=datetime.now(timezone.utc).replace(tzinfo=None) if reviewer else None,
                review_comment=comment,
            ))

        leave(workers[0], "Sick Leave", 7, 1, "approved", hr, "Approved (demo)")
        leave(workers[1], "Casual Leave", 21, 2, "rejected", manager, "Rejected (demo): team coverage")
        leave(workers[2], "Casual Leave", 14, 1, "submitted")
        leave(workers[3], "Sick Leave", 10, 1, "submitted")

        for n, (name, offset) in enumerate([("Demo Holiday: Founders Day", 30),
                                            ("Demo Holiday: Mid-year Break", 60),
                                            ("Demo Holiday: Year End", 90)]):
            db.add(models.Holiday(organization_id=org.id, name=name,
                                  date=today + timedelta(days=offset), holiday_type="Public",
                                  description="Synthetic demo holiday"))

        for w, text in [(workers[0], "I forgot to clock out on time; the session should end at 17:30."),
                        (workers[4], "My lunch break was logged twice; please remove the duplicate.")]:
            day = days[2].isoformat()
            db.add(models.AuditLog(
                organization_id=org.id, actor_id=w.id, target_id=w.id, entity="CorrectionRequest",
                action="CorrectionRequested",
                payload={"request_type": "time_entry", "period_from": day, "period_to": day,
                         "correction": text, "reason": "Demo correction request",
                         "evidence_filename": None, "status": "submitted"},
            ))

        db.commit()
        print(f"[OK] {ORG_NAME!r} (id {org.id}): {4 + len(workers)} users, 2 teams, 1 work pattern, "
              f"{sessions} sessions over {len(days)} weekdays, 4 leave requests, 3 holidays, "
              "2 correction requests. Logins: demo.admin / demo.hr / demo.manager / demo.finance / "
              f"demo.worker1-5 @{DOMAIN}.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
