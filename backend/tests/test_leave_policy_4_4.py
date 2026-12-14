"""Task 4.4 (F07, R24, R25, AT06): leave entitlement is each workspace's own
effective-dated policy. No built-in 15 days or 1.25 a month; balances show
earned, reserved, used and available with the breakdown behind them; comp-time
stays dormant until its claims can be verified.
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import pathlib
import uuid
from datetime import date, datetime, timedelta

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app import _tz
from app.leave import policy as leave_policy
from app.leave import router
from app.schedule_policy import keys as K
from database import models
from database.database import Base

TODAY = date(2026, 7, 15)          # mid leave year (January start)
MON, MON2 = date(2026, 8, 3), date(2026, 8, 10)
OLD = date(2000, 1, 1)
AL = "Annual Leave"
COMP = "Compensatory Leave"
_org_seq = itertools.count(968000)


@pytest.fixture(scope="session", autouse=True)
def _all_tables(engine):
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(_tz, "local_date", lambda *a, **k: TODAY)


@pytest.fixture(scope="module")
def app_(engine):
    import main
    return main.app


def _auth(user):
    from app.auth.service import create_access_token
    return {"Authorization": f"Bearer {create_access_token({'user_id': user.id})}"}


def _org(db, versions=None, **settings):
    oid = next(_org_seq)
    db.add(models.Organization(id=oid, name=f"Org{oid}"))
    db.flush()
    for day, pol in (versions or {}).items():
        db.add(models.LeavePolicyVersion(organization_id=oid, effective_from=day,
                                         policies=json.dumps(pol)))
    for k, v in settings.items():
        db.add(models.AppSettings(organization_id=oid, key=k, value=v))
    db.commit()
    return oid


def _user(db, org_id, joined=date(2024, 1, 1), role="employee"):
    u = models.User(name="W", email=f"w44_{uuid.uuid4().hex}@example.com", password="x",
                    role=role, is_active=True, organization_id=org_id,
                    employment_type="full_time",
                    official_start_date=datetime.combine(joined, datetime.min.time()))
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def _dt(day):
    return datetime.combine(day, datetime.min.time())


def _leave(db, user, start, days=1, status="submitted", hours=None, lt=AL):
    r = models.LeaveRequest(user_id=user.id, organization_id=user.organization_id,
                            leave_type=lt, from_date=_dt(start),
                            to_date=_dt(start + timedelta(days=days - 1)), description="t",
                            status=status, leave_days=days, leave_hours=hours)
    db.add(r)
    db.commit()
    return r


def _book(db, user):
    db.expire_all()
    return router._LeaveBook(db, user.organization_id, [user])


def _check(db, user, start, days=1, lt=AL):
    return router._run_validation(user.id, lt, _dt(start), _dt(start + timedelta(days=days - 1)),
                                  True, db, org_id=user.organization_id)


# ── No universal entitlement ─────────────────────────────────────────────────

def test_the_catalogue_carries_no_entitlement():
    assert all("limit" not in p and "accrual" not in p for p in router.LEAVE_POLICIES.values())


def test_no_entitlement_set_means_nothing_to_draw_from(db):
    u = _user(db, _org(db))
    b = _book(db, u).balance(u, AL)
    assert (b["configured"], b["earned"], b["available"]) == (False, 0.0, 0.0)
    assert b["breakdown"] == [{"label": "No entitlement is set for this leave type", "amount": None}]
    errors, flags, _ = _check(db, u, MON)
    assert "NO_ENTITLEMENT" in flags and any("has not set an entitlement" in e for e in errors)
    assert router._entitlement_text(router._get_effective_policies(db, u.organization_id)[AL]) \
        == "Not set by your workspace"


# ── AT06: mid-year joiner, accrual, carry-over ───────────────────────────────

def test_mid_year_joiner_is_prorated_from_joining(db):
    org = _org(db, {OLD: {AL: {"limit": 12, "accrual": 1}}})
    joiner, veteran = _user(db, org, joined=date(2026, 7, 1)), _user(db, org)
    b = _book(db, joiner).balance(joiner, AL)
    assert b["earned"] == pytest.approx(6.0)
    assert b["breakdown"][0]["label"] == "12 a year, prorated from joining on 01 Jul 2026"
    assert _book(db, veteran).balance(veteran, AL)["earned"] == 12.0


def test_proration_can_be_switched_off(db):
    org = _org(db, {OLD: {AL: {"limit": 12, "accrual": 1, "prorate": False}}})
    joiner = _user(db, org, joined=date(2026, 7, 1))
    assert _book(db, joiner).balance(joiner, AL)["earned"] == 12.0


def test_monthly_accrual_uses_the_version_in_force_each_month(db):
    org = _org(db, {OLD: {AL: {"limit": 12, "accrual_mode": "monthly"}},
                    date(2026, 4, 1): {AL: {"limit": 24, "accrual_mode": "monthly"}}})
    u = _user(db, org)
    b = _book(db, u).balance(u, AL)
    assert b["earned"] == pytest.approx(3 * 1 + 4 * 2)      # Jan-Mar at 1, Apr-Jul at 2
    assert b["entitlement"] == pytest.approx(3 * 1 + 9 * 2)  # the whole year
    assert b["breakdown"][0]["label"] == "Earned month by month to July 2026"


def test_a_scheduled_version_waits_for_its_date(db):
    org = _org(db, {OLD: {AL: {"limit": 10}}, date(2026, 9, 1): {AL: {"limit": 20}}})
    u = _user(db, org)
    assert _book(db, u).balance(u, AL)["earned"] == 10.0
    assert router._get_effective_policies(db, org)[AL]["limit"] == 10
    assert router._get_effective_policies(db, org, date(2026, 9, 1))[AL]["limit"] == 20


def test_unused_balance_carries_over_up_to_the_cap(db):
    org = _org(db, {OLD: {AL: {"limit": 10, "carryover_max": 5}}})
    light, heavy = _user(db, org), _user(db, org)
    _leave(db, light, date(2025, 3, 3), days=2, status="approved")
    _leave(db, heavy, date(2025, 3, 3), days=12, status="approved")   # 2025 had 10 + 5 carried
    b = _book(db, light).balance(light, AL)
    assert (b["carried_over"], b["earned"]) == (5.0, 15.0)
    assert {"label": "Carried over from the previous leave year", "amount": 5.0} in b["breakdown"]
    assert _book(db, heavy).balance(heavy, AL)["carried_over"] == 3.0
    plain = _user(db, _org(db, {OLD: {AL: {"limit": 10}}}))
    assert _book(db, plain).balance(plain, AL)["earned"] == 10.0


# ── AT06: earned / reserved / used / available ───────────────────────────────

def test_reserved_and_used_are_separate_and_explained(db):
    u = _user(db, _org(db, {OLD: {AL: {"limit": 10}}}))
    _leave(db, u, MON, days=2, status="submitted")
    _leave(db, u, MON2, status="approved")
    _leave(db, u, date(2026, 8, 17), status="locked_for_payroll")
    _leave(db, u, date(2026, 8, 24), days=3, status="rejected")
    v = _book(db, u).view(u, AL)
    assert v["categories"] == {"earned": 10.0, "reserved": 2.0, "used": 2.0, "available": 6.0}
    assert (v["remaining"], v["pending"], v["used"], v["configured"]) == (6.0, 2.0, 4.0, True)
    assert v["breakdown"] == [
        {"label": "Entitlement for this leave year", "amount": 10.0},
        {"label": "Reserved by 1 request(s) awaiting a decision", "amount": -2.0},
        {"label": "Used by 2 approved request(s)", "amount": -2.0},
    ]


def test_rejection_releases_the_reservation(db):
    u = _user(db, _org(db, {OLD: {AL: {"limit": 10}}}))
    r = _leave(db, u, MON, days=2)
    assert _book(db, u).balance(u, AL)["reserved"] == 2.0
    r.status = "rejected"
    db.commit()
    b = _book(db, u).balance(u, AL)
    assert (b["reserved"], b["available"]) == (0.0, 10.0)


def test_cancellation_releases_the_reservation(db, app_):
    u = _user(db, _org(db, {OLD: {AL: {"limit": 10}}}))
    r = _leave(db, u, MON, days=2)
    res = TestClient(app_).delete(f"/leave/{r.id}", params={"reason": "plans changed"},
                                  headers=_auth(u))
    assert res.status_code == 200, res.text
    assert _book(db, u).balance(u, AL)["reserved"] == 0.0


def test_a_second_request_sees_the_first_ones_reservation(db):
    u = _user(db, _org(db, {OLD: {AL: {"limit": 1}}}))
    assert "INSUFFICIENT_BALANCE" not in _check(db, u, MON)[1]
    _leave(db, u, MON)                                   # the first one is now reserved
    _, flags, unpaid = _check(db, u, MON2)
    assert "INSUFFICIENT_BALANCE" in flags and unpaid


def test_apply_locks_the_ledger_before_checking_the_balance(db, app_, monkeypatch):
    u = _user(db, _org(db, {OLD: {AL: {"limit": 10}}}))
    order, validate = [], router._run_validation
    monkeypatch.setattr(router, "_lock_leave_ledger", lambda s, uid: order.append(("lock", uid)))
    monkeypatch.setattr(router, "_run_validation",
                        lambda *a, **k: order.append(("check", a[0])) or validate(*a, **k))
    monkeypatch.setattr(router, "send_leave_request_to_admin", lambda **k: None)
    monkeypatch.setattr(router, "send_leave_submitted_to_employee", lambda *a, **k: None)
    res = TestClient(app_).post("/leave/apply", headers=_auth(u), data={
        "leave_type": AL, "from_date": MON.isoformat(), "to_date": MON.isoformat(),
        "description": "t"})
    assert res.status_code in (200, 201), res.text
    assert order[:2] == [("lock", u.id), ("check", u.id)]


def test_negative_allowance_lets_a_balance_go_below_zero_only_so_far(db):
    u = _user(db, _org(db, {OLD: {AL: {"limit": 2, "negative_max": 1}}}))
    _leave(db, u, MON, days=2)
    assert "INSUFFICIENT_BALANCE" not in _check(db, u, MON2)[1]
    _leave(db, u, MON2)
    v = _book(db, u).view(u, AL)
    assert (v["categories"]["available"], v["remaining"], v["negative_allowed"]) == (-1.0, 0.0, 1.0)
    assert "INSUFFICIENT_BALANCE" in _check(db, u, date(2026, 8, 11))[1]


# ── Hours as the unit ────────────────────────────────────────────────────────

def test_hours_unit_costs_the_workspace_daily_hours(db):
    org = _org(db, {OLD: {AL: {"limit": 12, "unit": "hours"}}},
               **{K.SETTING_EXPECTED_WORK_HOURS: "8:00"})
    u = _user(db, org)
    assert leave_policy.leave_hours_cost(db, u, MON, MON) == 8.0
    assert leave_policy.leave_hours_cost(db, u, MON, MON, is_half_day=True) == 4.0
    _leave(db, u, MON, hours=8.0)
    b = _book(db, u).balance(u, AL)
    assert (b["unit"], b["reserved"], b["available"]) == ("hours", 8.0, 4.0)
    assert "INSUFFICIENT_BALANCE" in _check(db, u, MON2)[1]          # 8 h asked, 4 h left


def test_hours_unit_without_daily_hours_cannot_be_costed(db):
    u = _user(db, _org(db, {OLD: {AL: {"limit": 40, "unit": "hours"}}}))
    errors, flags, _ = _check(db, u, MON)
    assert "HOURS_NOT_SET" in flags and errors


# ── Publishing a policy ──────────────────────────────────────────────────────

def _item(**terms):
    return {"leave_type": AL, "notice_days": 7, "doc_required": False,
            "monthly_accrual": 0, **terms}


def test_publishing_is_effective_dated(db, app_):
    org = _org(db, {OLD: {AL: {"limit": 10}}})
    admin, worker = _user(db, org, role="admin"), _user(db, org)
    c = TestClient(app_)
    res = c.put("/leave/policies", params={"effective_from": "2026-07-01"},
                json=[_item(annual_limit=18)], headers=_auth(admin))
    assert res.status_code == 400 and "past" in res.text
    res = c.put("/leave/policies", params={"effective_from": "2026-08-01", "reason": "new contract"},
                json=[_item(annual_limit=18, carryover_max=3)], headers=_auth(admin))
    assert res.status_code == 200 and res.json()["effective_from"] == "2026-08-01"
    assert router._get_effective_policies(db, org)[AL]["limit"] == 10
    assert router._get_effective_policies(db, org, date(2026, 8, 1))[AL]["limit"] == 18
    versions = c.get("/leave/policy-versions", headers=_auth(admin)).json()
    assert [(v["effective_from"], v["status"]) for v in versions] == [
        ("2026-08-01", "scheduled"), ("2000-01-01", "in force")]
    assert versions[0]["reason"] == "new contract"
    assert c.get("/leave/policy-versions", headers=_auth(worker)).status_code == 403


def test_an_entitlement_can_be_cleared_to_not_set(db, app_):
    org = _org(db, {OLD: {AL: {"limit": 10}}})
    admin = _user(db, org, role="admin")
    c = TestClient(app_)
    assert c.put("/leave/policies", json=[_item(annual_limit=None)],
                 headers=_auth(admin)).status_code == 200
    row = next(p for p in c.get("/leave/policies", headers=_auth(admin)).json()
               if p["leave_type"] == AL)
    assert (row["annual_limit"], row["entitlement_configured"]) == (None, False)


# ── R25: comp-time stays dormant ─────────────────────────────────────────────

def test_comp_time_is_hidden_and_refused(db, app_):
    from app.commercial.manifests import DORMANT
    assert "leave.comp_time" in DORMANT
    u = _user(db, _org(db, {OLD: {COMP: {"limit": 0}}}))
    c = TestClient(app_)
    types = [t["leave_type"] for t in c.get("/leave/types", headers=_auth(u)).json()]
    assert AL in types and COMP not in types
    res = c.post("/leave/apply", headers=_auth(u), data={
        "leave_type": COMP, "from_date": MON.isoformat(), "to_date": MON.isoformat(),
        "description": "t"})
    assert res.status_code == 403


# ── Migration: existing workspaces keep what they ran on ─────────────────────

def test_migration_freezes_each_workspaces_former_entitlements():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    eng = sa.create_engine("sqlite://")
    t = Base.metadata.tables
    Base.metadata.create_all(eng, tables=[t["organizations"], t["users"], t["app_settings"]])
    with eng.begin() as c:
        c.execute(sa.text("CREATE TABLE leave_requests (id INTEGER PRIMARY KEY)"))
        c.execute(sa.text("INSERT INTO organizations (id, name) VALUES (1, 'a'), (2, 'b')"))
        c.execute(sa.text(
            "INSERT INTO app_settings (organization_id, key, value) VALUES "
            "(2, 'leave_policies:2', '{\"Annual Leave\": {\"limit\": 20}}')"))
    path = (pathlib.Path(__file__).parents[1] / "alembic" / "versions"
            / "8b6c7d8e9f0a_leave_policy_versions.py")
    spec = importlib.util.spec_from_file_location("mig_8b6c", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with eng.begin() as conn:
        with Operations.context(MigrationContext.configure(conn)):
            mod.upgrade()
    with eng.connect() as c:
        rows = {o: (d, json.loads(p)) for o, d, p in c.execute(sa.text(
            "SELECT organization_id, effective_from, policies FROM leave_policy_versions"))}
        cols = [r[1] for r in c.execute(sa.text("PRAGMA table_info(leave_requests)"))]
    assert str(rows[1][0]) == "2000-01-01"
    assert rows[1][1][AL] == {"limit": 15, "accrual": 1.25}
    assert rows[1][1]["Maternity Leave"] == {"limit": 182}
    assert rows[2][1][AL] == {"limit": 20, "accrual": 1.25}       # its own setting kept
    assert "leave_hours" in cols
