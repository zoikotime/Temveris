// One CSV cell for every browser export. A cell starting with = + - @ (or tab
// / CR) runs as a formula when the file is opened in Excel or Sheets, so it is
// prefixed with ' and opens as text. Plain numbers such as -12.50 are left alone.
export const csvCell = (v) => {
  let s = v == null ? "" : String(v);
  if (/^[=+\-@\t\r]/.test(s) && !/^[+-]?\d+(\.\d+)?$/.test(s)) s = "'" + s;
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

export const csvRows = (rows, eol = "\n") => rows.map((r) => r.map(csvCell).join(",")).join(eol);
