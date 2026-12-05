"""Phase 7A/B2: the backend takes its product identity from app/brand.py.

Guard: no user-facing string literal in app/ or main.py spells the product name
or the support address; they read BRAND_NAME / BRAND_SUPPORT_EMAIL instead.
Docstrings, comments, User-Agent checks ("Temveris" in ua: must match the
desktop app's real UA) and installer file names stay literal.
"""
from __future__ import annotations

import ast
import pathlib

BACKEND = pathlib.Path(__file__).resolve().parents[1]
WORDS = ("Temveris", "support@temveris.example")
#: Copy pinned by golden/owner-ruled tests, routed through the brand in a later,
#: reviewed change (listed in docs/LOCAL_WALKTHROUGH.md).
ALLOWED = {
    "app/brand.py",
    "app/early_clock_out/copy_register.py",
    "app/compliance_evidence/append_only_ddl.py",
    "app/jurisdiction/outcomes.py",
}


def _hard_coded(path: pathlib.Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skip = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, (ast.Constant, ast.JoinedStr)):
            skip.add(id(node.value))                      # docstrings and bare strings
        if isinstance(node, ast.Compare) and any(isinstance(o, (ast.In, ast.NotIn)) for o in node.ops):
            skip.update(id(v) for v in [node.left, *node.comparators])
        if isinstance(node, ast.JoinedStr):
            skip.update(id(v) for v in ast.walk(node) if v is not node and isinstance(v, ast.Constant))
    for node in ast.walk(tree):
        if id(node) in skip:
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value
        elif isinstance(node, ast.JoinedStr):
            text = "".join(v.value for v in node.values if isinstance(v, ast.Constant))
        else:
            continue
        if any(w in text for w in WORDS) and not any(x in text for x in (".exe", ".dmg", ".deb", ".app")):
            yield node.lineno, text[:80]


def test_defaults_are_temveris():
    from app import brand
    assert brand.BRAND_NAME == "Temveris"
    assert brand.BRAND_TAGLINE == "The Trusted Record of Work"
    assert brand.BRAND_SUPPORT_EMAIL == "support@temveris.example"


def test_email_service_reads_the_brand_module():
    from app import brand, email_service
    assert email_service.EMAIL_LOGO_URL == brand.EMAIL_LOGO_URL
    assert email_service.BRAND == brand.BRAND_COLOR


def test_no_hard_coded_product_name_in_user_facing_strings():
    files = [BACKEND / "main.py", *(BACKEND / "app").rglob("*.py")]
    hits = []
    for f in files:
        rel = f.relative_to(BACKEND).as_posix()
        if rel in ALLOWED or "/tests/" in rel:
            continue
        hits += [(rel, line, text) for line, text in _hard_coded(f)]
    assert hits == [], hits
