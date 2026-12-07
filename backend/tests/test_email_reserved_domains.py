"""Reserved test domains (.example, .test, ...) never reach a mail transport."""
from app import email_service as es


def test_reserved_domains_skip_transport_real_domains_do_not(monkeypatch):
    calls = []
    monkeypatch.setattr(es, "DISABLE_EMAILS", False)
    monkeypatch.setattr(es, "RESEND_API_KEY", "x")
    monkeypatch.setattr(es, "_send_via_resend",
                        lambda to, *a, **k: calls.append(to) or {"ok": True, "error": None})

    for addr in ("demo.worker1@temveris.example", "a@b.test", "X@Y.INVALID", "a@host.localhost"):
        assert es._send(addr, "s", "<p>x</p>") is True
    assert calls == []

    assert es._send("someone@temveris.com", "s", "<p>x</p>") is True
    assert calls == ["someone@temveris.com"]
