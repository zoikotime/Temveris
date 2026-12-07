"""One CSV writer for every server export.

A cell starting with = + - @ (or tab / CR) runs as a formula when the file is
opened in Excel or Sheets, so it is prefixed with ' and opens as text. Plain
numbers such as -12.50 are left alone. Mirrors frontend/src/utils/csv.js.
"""
import csv
import re

_NUMBER = re.compile(r"[+-]?\d+(\.\d+)?")


def cell(v) -> str:
    s = "" if v is None else str(v)
    if s[:1] in ("=", "+", "-", "@", "\t", "\r") and not _NUMBER.fullmatch(s):
        return "'" + s
    return s


class writer:
    """Drop-in for csv.writer(f) that neutralises formula cells."""

    def __init__(self, f):
        self._w = csv.writer(f)

    def writerow(self, row):
        self._w.writerow([cell(v) for v in row])


if __name__ == "__main__":
    import io
    assert cell("=HYPERLINK(\"x\")") == "'=HYPERLINK(\"x\")"
    assert cell("@SUM(A1)") == "'@SUM(A1)" and cell("+1+1") == "'+1+1"
    assert cell("-12.50") == "-12.50" and cell(None) == "" and cell("Ann") == "Ann"
    buf = io.StringIO(); writer(buf).writerow(["=1+1", "a,b"])
    assert buf.getvalue() == "'=1+1,\"a,b\"\r\n", buf.getvalue()
    print("ok")
