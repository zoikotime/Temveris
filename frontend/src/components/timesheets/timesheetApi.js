// Shared by the worker's week panel and the reviewer queue (task 4.5).
import { API_BASE } from "../../config";
import { readToken } from "../../api/authStorage";

export async function timesheetApi(path, { method = "GET", body } = {}) {
  const res = await fetch(`${API_BASE}/timesheets${path}`, {
    method,
    headers: {
      Authorization: `Bearer ${readToken()}`,
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed");
  return data;
}

export const fmtHours = (secs) => {
  const m = Math.round((secs || 0) / 60);
  return `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, "0")}m`;
};

export const fmtDay = (iso, opts = { day: "numeric", month: "short" }) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, opts);

export const STATUS_LABEL = {
  draft: "Draft", submitted: "Submitted", in_review: "In review",
  approved: "Approved", returned: "Returned", rejected: "Rejected",
};

export const statusColors = (C, status) => ({
  draft:     [C.textSub, C.surface2],
  submitted: [C.brand, C.brandBg],
  in_review: [C.brand, C.brandBg],
  approved:  [C.green, C.greenBg],
  returned:  [C.warn, C.warnBg],
  rejected:  [C.red, C.redBg],
}[status] || [C.textSub, C.surface2]);
