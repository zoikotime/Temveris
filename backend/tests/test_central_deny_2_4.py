"""Task 2.4 (R12, handoff P1.7): the server denies excluded capabilities itself.

Plan gating stays behind the commercial rollout (off by default). The central
deny does not: an excluded capability or an unknown key is refused on every
request, with the master switch off and with the kill-switch engaged.
"""
import pathlib
import re

import pytest
from fastapi import HTTPException

from app.commercial import enforcement, manifests


@pytest.fixture(autouse=True)
def _rollout_off(monkeypatch):
    monkeypatch.delenv("ENTITLEMENT_ENFORCEMENT", raising=False)


@pytest.mark.parametrize("key", sorted(manifests.GLOBALLY_DENIED) + ["reports.advancd"])
@pytest.mark.parametrize("kill", [False, True])
def test_excluded_or_unknown_capability_is_refused_whatever_the_rollout(key, kill):
    if kill:
        enforcement.kill_enforcement()
    try:
        with pytest.raises(HTTPException) as exc:
            enforcement._gate_capability(None, None, key, writable=False)
    finally:
        enforcement.arm_enforcement()
    assert exc.value.status_code == 403
    assert exc.value.detail["feature"] == key
    assert exc.value.detail["decision"] == manifests.DENY


def test_plan_gated_capability_still_passes_while_rollout_is_off():
    assert enforcement._gate_capability(None, None, "reports.advanced", writable=True) is None


def test_enterprise_override_cannot_grant_an_excluded_capability():
    from app.commercial import entitlements
    key = sorted(manifests.GLOBALLY_DENIED)[0]
    profile = {"features": {}, "limits": {}, "capabilities": {key: manifests.DENY}}
    out = entitlements._apply_enterprise_overrides(
        profile, {"capabilities": {key: manifests.ALLOW, "reports.advanced": manifests.ALLOW}})
    assert out["capabilities"][key] == manifests.DENY
    assert out["capabilities"]["reports.advanced"] == manifests.ALLOW


def test_every_wired_capability_is_a_known_allowed_key():
    app_dir = pathlib.Path(__file__).resolve().parents[1] / "app"
    pat = re.compile(r'require_(?:writable_)?capability\(\s*"([^"]+)"')
    wired = {k for p in app_dir.rglob("*.py") for k in pat.findall(p.read_text(encoding="utf-8"))}
    assert wired, "no gated routes found"
    assert not {k for k in wired if k not in manifests.FEATURES or k in manifests.GLOBALLY_DENIED}
