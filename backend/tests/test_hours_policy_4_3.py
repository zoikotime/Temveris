"""Task 4.3 (R24, AT05): workweek, shift length, tolerance and overtime are
workspace data. No built-in 8h day, no 8:45 threshold; early departure is an
exception to report, never a block.
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import pathlib
import uuid
from datetime import date, datetime

import pytest
import sqlalchemy as sa

from database import models
from database.database import Base
from app.schedule_policy import keys as K
from app.schedule_policy.classify import (
    ArrivalStatus, DepartureStatus, classify_arrival, classify_departure,
)
from app.schedule_policy.resolver import resolve_work_schedule, resolve_work_schedules_over

MONDAY, TUESDAY = date(2026, 8, 3), date(2026, 8, 4)
H = 3600
_org_seq = itertools.count(967000)


@pytest.fixture(scope="session", autouse=True)
def _all_tables(engine):
    Base.metadata.create_all(engine)
    yield


def _org(db, **settings):
    oid = next(_org_seq)
    db.add(models.Organization(id=oid, name=f"Org{oid}"))
    db.flush()
    for k, v in settings.items():
        db.add(models.AppSettings(organization_id=oid, key=k, value=v))
    db.commit()
    return oid


def _user(db, org_id, emp_type="full_time"):
    u = models.User(name="W", email=f"w43_{uuid.uuid4().hex}@example.com",
                    role="employee", is_active=True, organization_id=org_id,
                    employment_type=emp_type)
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def _at(day, hh, mm):
    return datetime(day.year, day.month, day.day, hh, mm)


# ── No built-in hours ────────────────────────────────────────────────────────

def test_unconfigured_workspace_measures_nothing(db):
    u = _user(db, _org(db))
    s = resolve_work_schedule(db, u, MONDAY)
    assert s.expected_work_seconds is None and s.overtime_after_seconds is None
    for worked in (1 * H, 14 * H):
        assert classify_departure(worked, s).status is DepartureStatus.COMPLETE


def test_workspace_hours_and_overtime_threshold(db):
    org = _org(db, **{K.SETTING_EXPECTED_WORK_HOURS: "7:30",
                      K.SETTING_OVERTIME_AFTER_HOURS: "9:00"})
    s = resolve_work_schedule(db, _user(db, org), MONDAY)
    assert (s.expected_work_seconds, s.overtime_after_seconds) == (7.5 * H, 9 * H)
    early = classify_departure(7 * H, s)
    assert (early.status, early.shortfall_seconds) == (DepartureStatus.EARLY, 1800)
    assert classify_departure(int(8.5 * H), s).status is DepartureStatus.COMPLETE
    over = classify_departure(int(9.5 * H), s)
    assert (over.status, over.overtime_seconds) == (DepartureStatus.OVERTIME, 1800)


def test_overtime_starts_after_expected_hours_when_unset(db):
    org = _org(db, **{K.SETTING_EXPECTED_WORK_HOURS: "8:00"})
    s = resolve_work_schedule(db, _user(db, org), MONDAY)
    assert s.overtime_after_seconds is None
    over = classify_departure(9 * H, s)
    assert (over.status, over.overtime_seconds) == (DepartureStatus.OVERTIME, H)


def test_batched_resolver_agrees(db):
    org = _org(db, **{K.SETTING_EXPECTED_WORK_HOURS: "6:00",
                      K.SETTING_OVERTIME_AFTER_HOURS: "7:00"})
    u = _user(db, org)
    b = resolve_work_schedules_over(db, [u], [MONDAY])[MONDAY][u.id]
    assert (b.expected_work_seconds, b.overtime_after_seconds) == (6 * H, 7 * H)


# ── Tenant tolerances ────────────────────────────────────────────────────────

def test_grace_differs_per_workspace(db):
    strict = _org(db, **{K.SETTING_SHIFT_START_TIME: "09:00", K.SETTING_GRACE_MINUTES: "5"})
    lenient = _org(db, **{K.SETTING_SHIFT_START_TIME: "09:00", K.SETTING_GRACE_MINUTES: "30"})
    arrive = _at(MONDAY, 9, 20)
    a = classify_arrival(arrive, resolve_work_schedule(db, _user(db, strict), MONDAY), arrive)
    b = classify_arrival(arrive, resolve_work_schedule(db, _user(db, lenient), MONDAY), arrive)
    assert a.status is ArrivalStatus.LATE
    assert b.status is ArrivalStatus.PRESENT


# ── Planned vs actual uses that day's shift ──────────────────────────────────

def test_edited_shift_applies_to_its_own_day_only(db):
    org = _org(db, **{K.SETTING_SHIFT_START_TIME: "09:00", K.SETTING_GRACE_MINUTES: "5"})
    u = _user(db, org)
    for day, start in ((MONDAY, "09:00"), (TUESDAY, "11:00")):
        db.add(models.ShiftAssignment(organization_id=org, user_id=u.id, date=day.isoformat(),
                                      start_time=start, end_time="18:00", status="scheduled"))
    db.commit()
    mon = classify_arrival(_at(MONDAY, 10, 30), resolve_work_schedule(db, u, MONDAY), _at(MONDAY, 10, 30))
    tue = classify_arrival(_at(TUESDAY, 10, 30), resolve_work_schedule(db, u, TUESDAY), _at(TUESDAY, 10, 30))
    assert mon.status in (ArrivalStatus.LATE, ArrivalStatus.VERY_LATE)
    assert tue.status is ArrivalStatus.PRESENT


# ── The 8:45 threshold is gone ───────────────────────────────────────────────

def test_old_threshold_key_is_retired(db):
    from fastapi.testclient import TestClient
    from app.auth.service import create_access_token
    from app.settings import scope
    from app.settings.router import DEFAULTS
    import main

    assert "work_hours_threshold" not in DEFAULTS
    assert "work_hours_threshold" not in scope.KEY_META
    assert "8:45" not in DEFAULTS.values()
    assert K.SETTING_OVERTIME_AFTER_HOURS in DEFAULTS

    org = _org(db)
    admin = models.User(name="A", email=f"a43_{uuid.uuid4().hex}@x.com", password="x",
                        role="admin", is_active=True, organization_id=org)
    db.add(admin); db.commit(); db.refresh(admin)
    hdr = {"Authorization": f"Bearer {create_access_token({'user_id': admin.id})}"}
    r = TestClient(main.app, raise_server_exceptions=False).put(
        "/settings/update", json={"settings": {"work_hours_threshold": "6:00"}}, headers=hdr)
    assert r.status_code == 400, r.text[:200]


# ── Migration: existing workspaces keep their hours ──────────────────────────

def _run_migration(engine):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    path = pathlib.Path(__file__).parents[1] / "alembic" / "versions" / "7f4a5b6c8d9e_workspace_daily_hours.py"
    spec = importlib.util.spec_from_file_location("mig_7f4a", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with engine.begin() as conn:
        with Operations.context(MigrationContext.configure(conn)):
            mod.upgrade()


def test_migration_seeds_what_each_workspace_resolved_to():
    eng = sa.create_engine("sqlite://")
    t = Base.metadata.tables
    Base.metadata.create_all(eng, tables=[t["organizations"], t["users"], t["app_settings"]])
    with eng.begin() as c:
        c.execute(sa.text("INSERT INTO organizations (id, name) VALUES (1, 'a'), (2, 'b')"))
        c.execute(sa.text("INSERT INTO users (email, name, organization_id, employment_type) VALUES "
                          "('x@a', 'x', 1, 'Contractor'), ('y@b', 'y', 2, 'pt')"))
        c.execute(sa.text(
            "INSERT INTO app_settings (organization_id, key, value) VALUES "
            "(2, 'expected_work_durations', '{\"full_time\": \"9:00\"}'), "
            "(2, 'work_hours_threshold', '7:30')"))
    _run_migration(eng)
    with eng.connect() as c:
        rows = dict(c.execute(sa.text(
            "SELECT organization_id, value FROM app_settings WHERE key = 'expected_work_durations' "
            "AND team_key IS NULL AND user_id IS NULL")).fetchall())
    assert json.loads(rows[1]) == {"full_time": "8:00", "part_time": "4:00", "contract": "8:00",
                                   "contractor": "8:00", "intern": "8:00"}
    assert json.loads(rows[2]) == {"full_time": "9:00", "part_time": "4:00", "contract": "7:30",
                                   "intern": "7:30"}
