"""Task 5.1 (F10, R28, AT08): audit rows carry the Spec E fields, are written
in the same transaction as the change they record, and cannot be edited or
deleted; the timeline and the export agree on actor, role, version, policy and
decision.
"""
from __future__ import annotations

import ast
import csv
import hashlib
import importlib.util
import io
import itertools
import json
import pathlib
import re
import uuid
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from app import _tz
from app.audit_evidence import AuditHistoryError, POSTGRES_APPEND_ONLY_DDL
from app.clock_session_boundary import models as _boundary_models  # noqa: F401  (table for admin-clock)
from app.workspace import audit_governance as _audit_governance  # noqa: F401  (export tables)
from database import models
from database.database import Base

TODAY = date(2026, 7, 15)
LAST_WEEK = "2026-07-08"
_org_seq = itertools.count(970000)
BACKEND = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session", autouse=True)
def _all_tables(engine):
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(_tz, "local_date", lambda *a, **k: TODAY)


@pytest.fixture(scope="module")
def client(engine):
    import main
    return TestClient(main.app)


def _auth(user, **extra):
    from app.auth.service import create_access_token
    return {"Authorization": f"Bearer {create_access_token({'user_id': user.id})}", **extra}


def _user(db, org, role="employee"):
    u = models.User(name=f"{role}-{uuid.uuid4().hex[:4]}", email=f"t51_{uuid.uuid4().hex}@example.com",
                    password="x", role=role, is_active=True, organization_id=org)
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


@pytest.fixture
def world(db):
    org = next(_org_seq)
    db.add(models.Organization(id=org, name=f"Org{org}"))
    db.add(models.LeavePolicyVersion(organization_id=org, effective_from=date(2026, 1, 1), policies="{}"))
    db.commit()
    w = {"org": org, "worker": _user(db, org), "admin": _user(db, org, "admin"), "hr": _user(db, org, "hr")}
    db.add(models.ClockSession(user_id=w["worker"].id, organization_id=org,
                               clock_in_time=datetime(2026, 7, 6, 4), clock_out_time=datetime(2026, 7, 6, 10),
                               total_seconds=6 * 3600, break_seconds=0))
    db.commit()
    return w


def _rows(db, org, action):
    db.expire_all()
    return (db.query(models.AuditLog)
              .filter(models.AuditLog.organization_id == org, models.AuditLog.action == action)
              .order_by(models.AuditLog.id).all())


def _approve_a_week(client, w):
    ts = client.post("/timesheets/me/submit", json={"week": LAST_WEEK, "note": "all in"},
                     headers=_auth(w["worker"], **{"X-Client-Type": "desktop"})).json()
    res = client.post(f"/timesheets/{ts['id']}/decision", json={"decision": "approved"},
                      headers=_auth(w["admin"]))
    assert res.status_code == 200, res.text
    return ts


# ── Fields ───────────────────────────────────────────────────────────────────

def test_the_server_fills_who_where_and_when(client, world, db):
    _approve_a_week(client, world)
    sub = _rows(db, world["org"], "TimesheetSubmitted")[0]
    assert (sub.actor_role, sub.actor_scope, sub.source_channel) == ("employee", "self", "desktop")
    assert sub.source_reference == "POST /timesheets/me/submit"
    assert sub.received_at is not None and sub.captured_at == sub.received_at
    assert sub.timezone == _tz.org_timezone_name(db, world["org"]) and sub.local_date is not None
    assert (sub.record_version, sub.previous_version, sub.outcome, sub.reason) == (1, None, "submitted", "all in")
    assert sub.delta == {"status": ["draft", "submitted"]}

    dec = _rows(db, world["org"], "TimesheetApproved")[0]
    assert (dec.actor_role, dec.actor_scope, dec.source_channel) == ("admin", "workspace", "web")
    assert dec.source_reference.startswith("POST /timesheets/") and dec.outcome == "approved"
    assert dec.delta == {"status": ["submitted", "approved"]}


def test_rows_written_outside_a_request_are_marked_system(db, world):
    db.add(models.AuditLog(organization_id=world["org"], actor_id=None, entity="Job", action="Ran"))
    db.commit()
    row = _rows(db, world["org"], "Ran")[0]
    assert (row.source_channel, row.source_reference, row.actor_role) == ("system", None, None)


def test_a_leave_decision_records_reason_and_the_policy_in_force(client, world, db):
    r = models.LeaveRequest(user_id=world["worker"].id, organization_id=world["org"], leave_type="Unpaid Leave",
                            from_date=datetime(2026, 8, 3), to_date=datetime(2026, 8, 3),
                            description="t", status="submitted")
    db.add(r)
    db.commit()
    res = client.put(f"/leave/{r.id}/status", json={"status": "rejected", "comment": "Team is short that day"},
                     headers=_auth(world["hr"]))
    assert res.status_code == 200, res.text
    row = _rows(db, world["org"], "LeaveRejected")[0]
    pv = db.query(models.LeavePolicyVersion).filter_by(organization_id=world["org"]).one()
    assert (row.outcome, row.reason, row.actor_role) == ("rejected", "Team is short that day", "hr")
    assert (row.policy_ref, row.policy_version) == (f"leave_policy_versions:{pv.id}", "effective 2026-01-01")
    assert row.delta == {"status": ["submitted", "rejected"]}


def test_an_admin_clock_edit_is_recorded_with_its_reason_and_delta(client, world, db):
    res = client.post(f"/employees/{world['worker'].id}/admin-clock",
                      json={"date": "2026-07-06", "clock_out_time": "17:00", "reason": "Forgot to clock out"},
                      headers=_auth(world["admin"]))
    assert res.status_code == 200, res.text
    row = _rows(db, world["org"], "ClockSessionAdjusted")[0]
    assert (row.reason, row.outcome) == ("Forgot to clock out", "adjusted")
    assert list(row.delta) == ["clock_out"] and row.delta["clock_out"][0] != row.delta["clock_out"][1]


def test_time_adjustments_are_in_the_workspace_audit(client, world, db):
    res = client.post(f"/employees/{world['worker'].id}/time-adjustments",
                      json={"date": "2026-07-07", "minutes": 30, "reason": "Site visit not tracked"},
                      headers=_auth(world["admin"]))
    assert res.status_code in (200, 201), res.text
    row = _rows(db, world["org"], "TimeAdjustmentCreated")[0]
    assert (row.reason, row.outcome) == ("Site visit not tracked", "added")


def test_the_waiting_period_and_its_audit_row_commit_together(client, world, db):
    res = client.put("/leave/settings/waiting-period", json={"months": 3}, headers=_auth(world["admin"]))
    assert res.status_code == 200, res.text
    assert _rows(db, world["org"], "WaitingPeriodUpdated")[0].delta == {"months": [None, "3"]}


# ── Append-only ──────────────────────────────────────────────────────────────

def test_audit_rows_cannot_be_edited_or_deleted(db, world):
    row = models.AuditLog(organization_id=world["org"], actor_id=world["admin"].id, entity="X", action="Y",
                          payload={"a": 1})
    db.add(row)
    db.commit()
    row.payload = {"a": 2}
    with pytest.raises(AuditHistoryError):
        db.commit()
    db.rollback()
    db.delete(row)
    with pytest.raises(AuditHistoryError):
        db.commit()
    db.rollback()
    row.reason = "rewritten"
    with pytest.raises(AuditHistoryError):
        db.flush()
    db.rollback()


def test_clearing_a_deleted_users_reference_is_allowed(db, world):
    row = models.AuditLog(organization_id=world["org"], actor_id=world["admin"].id, entity="X", action="FkNull")
    db.add(row)
    db.commit()
    row.actor_id = None          # what ON DELETE SET NULL does when the user is deleted
    db.commit()
    assert _rows(db, world["org"], "FkNull")[0].actor_id is None


def test_postgres_refuses_update_delete_and_truncate():
    ddl = " ".join(POSTGRES_APPEND_ONLY_DDL)
    assert "BEFORE UPDATE OR DELETE ON audit_logs" in ddl and "BEFORE TRUNCATE ON audit_logs" in ddl
    assert "current_setting('temveris.audit_purge', true)" in ddl
    listeners = models.AuditLog.__table__.dispatch.after_create
    assert len(listeners) >= len(POSTGRES_APPEND_ONLY_DDL)


def test_a_workspace_purge_lifts_the_guard_only_for_itself():
    import inspect
    from app.audit_evidence import allow_audit_purge
    from app.org.deletion_service import purge_organization
    src = inspect.getsource(purge_organization)
    assert src.index("allow_audit_purge(db)") < src.index("# ── 1. User-scoped")
    assert "'on', true" in inspect.getsource(allow_audit_purge)   # set_config(..., is_local=true)


def test_help_tickets_change_status_without_rewriting_the_ticket(client, world, db):
    body = {"topic": "technical", "subject": "Agent will not start",
            "description": "The desktop app closes straight after sign-in on my laptop every time.",
            "diagnostic_consent": True}
    res = client.post("/worker/help/tickets", json=body, headers=_auth(world["worker"]))
    assert res.status_code == 201, res.text
    t = res.json()
    original = db.get(models.AuditLog, t["raw_id"]).payload
    res = client.post(f"/worker/help/tickets/{t['id']}/escalate",
                      json={"reason": "Nobody has answered for a week and I cannot work at all."},
                      headers=_auth(world["worker"]))
    assert res.status_code == 201, res.text
    db.expire_all()
    assert db.get(models.AuditLog, t["raw_id"]).payload == original
    listed = client.get("/worker/help/tickets", headers=_auth(world["worker"])).json()
    assert [x["status"] for x in listed if x["raw_id"] == t["raw_id"]] == ["escalated"]


# ── Access, timeline and export ──────────────────────────────────────────────

def test_the_audit_log_api_is_for_admins_and_hr(client, world):
    assert client.get("/api/audit-logs", headers=_auth(world["worker"])).status_code == 403
    rows = client.get("/api/audit-logs", headers=_auth(world["admin"])).json()
    assert all("actor_role" in r and "outcome" in r for r in rows)


def test_work_evidence_endpoints_show_workers_only_their_own_records(client, world, db):
    w, other = world["worker"], world["hr"]
    db.add(models.AuditLog(organization_id=world["org"], actor_id=other.id, entity="X", action="OtherAct"))
    db.add(models.AuditLog(organization_id=world["org"], actor_id=w.id, entity="X", action="OwnAct"))
    db.commit()
    for path in (f"/api/evidence?user_id={other.id}", f"/api/wec/audit-trail?user_id={other.id}",
                 f"/api/wec/verify-chain/{other.id}"):
        assert client.get(path, headers=_auth(w)).status_code == 403, path
    trail = client.get("/api/wec/audit-trail", headers=_auth(w)).json()["audit_logs"]
    assert trail and {r["actor_id"] for r in trail} == {w.id}
    assert client.get(f"/api/wec/audit-trail?user_id={other.id}", headers=_auth(world["admin"])).status_code == 200


def test_timeline_and_export_agree_on_actor_role_version_policy_and_decision(client, world, db):
    _approve_a_week(client, world)
    admin = db.get(models.User, world["admin"].id)
    admin.role = "hr"                          # a later role change does not rewrite history
    db.commit()
    events = client.get("/api/workspace/audit/events", params={"q": "TimesheetApproved"},
                        headers=_auth(world["hr"])).json()["events"]
    ev = next(e for e in events if e["event"] == "TimesheetApproved")
    res = client.get("/api/workspace/audit/export", params={"reason": "AT08 check"}, headers=_auth(world["hr"]))
    assert res.status_code == 200, res.text
    assert res.headers["X-Content-SHA256"] == hashlib.sha256(res.content).hexdigest()
    row = next(r for r in csv.DictReader(io.StringIO(res.text)) if r["EventID"] == ev["id"])
    assert ev["role"] == row["Role"] == "Admin" and row["RoleAtTime"] == ev["actor_role"] == "admin"
    assert row["Actor"] == ev["actor"]
    assert (row["Version"], row["Outcome"], row["Policy"]) == (str(ev["record_version"]), ev["outcome"], "")
    assert json.loads(row["Delta"]) == ev["delta"]
    export_row = _rows(db, world["org"], "audit.export.generated")[-1]
    assert export_row.reason == "AT08 check" and export_row.payload["sha256"] == res.headers["X-Content-SHA256"]


# ── One transaction ──────────────────────────────────────────────────────────

AUDIT_WRITE = re.compile(r"AuditLog\(|\b(_audit|_log_audit|write_audit)\(")

#: Functions that commit before writing an audit row, and why that is right.
COMMIT_THEN_AUDIT_OK = {
    ("app/auth/service.py", "forgot_password"): "the row audits the email send, which follows the saved code",
    ("app/leave/router.py", "update_leave_status"): "the decision commits with its row; the later row audits the notification",
    ("app/super_admin/router.py", "suspend_organization"): "the early commit is the idempotent re-suspend, which writes no row",
    ("app/employees/router.py", "team_status"): "notices from a read; no business change precedes them",
}


def _commit_before_audit():
    found = set()
    for path in list((BACKEND / "app").rglob("*.py")) + [BACKEND / "main.py"]:
        src = path.read_text(encoding="utf-8")
        if not AUDIT_WRITE.search(src):
            continue
        lines = src.splitlines()
        for fn in ast.walk(ast.parse(src)):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            body = lines[fn.lineno - 1:fn.end_lineno]
            inner = [n for n in ast.walk(fn) if n is not fn and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                     and AUDIT_WRITE.search("\n".join(lines[n.lineno - 1:n.end_lineno]))]
            if inner or fn.name in ("_audit", "_log_audit", "write_audit"):
                continue
            seq = "".join("A" if AUDIT_WRITE.search(l) else "C" if ".commit()" in l else "" for l in body)
            if "A" in seq and "C" in seq[:seq.index("A")]:
                found.add((path.relative_to(BACKEND).as_posix(), fn.name))
    return found


def test_changes_and_their_audit_rows_commit_together():
    assert _commit_before_audit() <= set(COMMIT_THEN_AUDIT_OK), \
        sorted(_commit_before_audit() - set(COMMIT_THEN_AUDIT_OK))


# ── Copy and schema ──────────────────────────────────────────────────────────

def test_no_unbacked_immutable_or_tamper_evident_claims_in_the_fixed_copy():
    root = BACKEND.parent
    for rel in ("frontend/src/components/BillingModule.jsx", "frontend/src/components/PayrollCalculatorModule.jsx",
                "frontend/src/components/workspace/SecurityCenter.jsx",
                "frontend/src/components/workspace/WorkspaceSettingsTabs.jsx", "frontend/src/pages/SuperAdmin.jsx",
                "backend/app/billing/service.py", "backend/app/commercial/manifests.py",
                "backend/app/kairos/data/knowledge.json"):
        text = (root / rel).read_text(encoding="utf-8")
        assert not re.search(r"[Ii]mmutabl|[Tt]amper-evident|[Cc]ryptographically verified", text), rel


def test_migration_adds_the_fields_and_the_trigger():
    path = BACKEND / "alembic/versions/ad5e1f0b2c31_audit_evidence_fields.py"
    spec = importlib.util.spec_from_file_location("m51", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.down_revision == "9c7d8e9f0a1b"
    model_cols = set(models.AuditLog.__table__.columns.keys())
    assert {name for name, _t in mod.COLUMNS} <= model_cols
    assert mod.POSTGRES_APPEND_ONLY_DDL is POSTGRES_APPEND_ONLY_DDL
