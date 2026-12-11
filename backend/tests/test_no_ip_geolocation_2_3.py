"""Task 2.3 (handoff X8): no IP geolocation.

* /detect-language, which sent each visitor's IP to a geolocation service in
  cleartext, is gone.
* No backend source calls a geolocation service.
* The sign-in IP report lists IPs only, with no location or ISP.
"""
from __future__ import annotations

import inspect
import pathlib
import re

GEO_HOSTS = re.compile(r"ip-api\.com|ipapi\.co|ipinfo\.io|geoip|ipgeolocation", re.I)
ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_the_route_is_gone():
    import main
    assert [r.path for r in main.app.routes if getattr(r, "path", "") == "/detect-language"] == []


def test_no_source_calls_a_geolocation_service():
    files = [ROOT / "main.py", *(ROOT / "app").rglob("*.py")]
    assert [str(f) for f in files if GEO_HOSTS.search(f.read_text(encoding="utf-8"))] == []


def test_the_sign_in_ip_report_has_no_location_fields():
    from app.reports.router import login_ip_report
    src = inspect.getsource(login_ip_report)
    for field in ('"city"', '"region"', '"country"', '"isp"', "ip_details"):
        assert field not in src, field
