/**
 * The reviewer's timesheet queue (task 4.5): admin and HR see the workspace, a
 * manager sees the teams they head, and nobody sees their own. Return, reject
 * and reopen need a reason; the history keeps every earlier decision.
 */
import React, { useCallback, useEffect, useState } from "react";
import { useTheme } from "../../context/ThemeContext";
import { timesheetApi, fmtDay, fmtHours } from "./timesheetApi";
import { StatusPill, RevisionHistory, WeekDays } from "./TimesheetParts";

const FILTERS = [
  ["submitted,in_review", "Waiting"],
  ["approved", "Approved"],
  ["returned", "Returned"],
  ["rejected", "Rejected"],
];

const ACTION_LABEL = {
  start_review: "Start review", approve: "Approve", return: "Return to worker",
  reject: "Reject", reopen: "Reopen",
};
// Actions that need a reason, and how the prompt names them.
const REASON_FOR = { return: "return this week", reject: "reject this week", reopen: "reopen this week" };
const NEEDS_REASON = new Set(Object.keys(REASON_FOR));

export default function TimesheetApprovals() {
  const { C } = useTheme();
  const [filter, setFilter] = useState(FILTERS[0][0]);
  const [rows, setRows] = useState(null);
  const [detail, setDetail] = useState(null);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const loadList = useCallback(() => {
    timesheetApi(`?status=${encodeURIComponent(filter)}`)
      .then((d) => { setRows(d); setError(""); })
      .catch((e) => setError(e.message));
  }, [filter]);
  useEffect(() => { loadList(); }, [loadList]);

  const open = (id) => {
    timesheetApi(`/${id}`)
      .then((d) => { setDetail(d); setReason(""); setError(""); })
      .catch((e) => setError(e.message));
  };

  const act = async (action) => {
    if (NEEDS_REASON.has(action) && !reason.trim()) {
      setError(`Give a reason to ${REASON_FOR[action]}.`);
      return;
    }
    const call = {
      start_review: ["/start-review"],
      approve: ["/decision", { decision: "approved" }],
      return: ["/decision", { decision: "returned", reason }],
      reject: ["/decision", { decision: "rejected", reason }],
      reopen: ["/reopen", { reason }],
    }[action];
    setBusy(true);
    try {
      setDetail(await timesheetApi(`/${detail.id}${call[0]}`, { method: "POST", body: call[1] }));
      setReason("");
      setError("");
      loadList();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const chip = (active) => ({
    padding: "6px 14px", borderRadius: 999, fontSize: 12.5, fontWeight: 600, cursor: "pointer",
    fontFamily: "inherit", border: `1.5px solid ${active ? C.brand : C.border}`,
    background: active ? C.brandBg : C.surface, color: active ? C.brand : C.textSub,
  });
  const btn = (primary) => ({
    padding: "8px 16px", borderRadius: C.rSm, fontSize: 13, fontWeight: 700, cursor: "pointer",
    fontFamily: "inherit", border: primary ? "none" : `1px solid ${C.border}`,
    background: primary ? C.brand : C.surface, color: primary ? "#fff" : C.text, opacity: busy ? 0.6 : 1,
  });
  const shown = detail && (detail.submitted || detail.recorded);

  return (
    <section aria-label="Timesheet approvals" style={{ display: "grid", gap: 14 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
        <h3 style={{ margin: "0 8px 0 0", fontSize: 15, color: C.text }}>Timesheet approvals</h3>
        {FILTERS.map(([value, label]) => (
          <button key={value} onClick={() => { setFilter(value); setDetail(null); }} style={chip(filter === value)}>
            {label}
          </button>
        ))}
      </div>

      {error && <p role="alert" style={{ margin: 0, fontSize: 13, color: C.error }}>{error}</p>}

      <div style={{ display: "grid", gridTemplateColumns: "minmax(260px, 1fr) minmax(0, 2fr)", gap: 14, alignItems: "start" }}>
        <div style={{ border: `1px solid ${C.border}`, borderRadius: C.r, background: C.surface, overflow: "hidden" }}>
          {rows === null ? (
            <p style={{ margin: 0, padding: 16, fontSize: 13, color: C.textSub }}>Loading…</p>
          ) : rows.length === 0 ? (
            <p style={{ margin: 0, padding: 16, fontSize: 13, color: C.textSub }}>
              {filter === FILTERS[0][0] ? "No timesheets are waiting for you." : "None yet."}
            </p>
          ) : rows.map((r) => (
            <button key={r.id} onClick={() => open(r.id)}
              style={{ display: "flex", width: "100%", textAlign: "left", gap: 10, alignItems: "center",
                       padding: "10px 14px", border: "none", borderBottom: `1px solid ${C.borderLight}`,
                       background: detail?.id === r.id ? C.brandBg : "transparent", cursor: "pointer", fontFamily: "inherit" }}>
              <span style={{ flex: 1, minWidth: 0 }}>
                <span style={{ display: "block", fontSize: 13.5, fontWeight: 700, color: C.text }}>{r.user_name}</span>
                <span style={{ fontSize: 12, color: C.textSub }}>
                  {fmtDay(r.period_start)} to {fmtDay(r.period_end)}{r.totals ? `, ${fmtHours(r.totals.total_seconds)}` : ""}
                </span>
              </span>
              <StatusPill C={C} status={r.status} />
            </button>
          ))}
        </div>

        <div style={{ border: `1px solid ${C.border}`, borderRadius: C.r, background: C.surface, padding: "16px 20px", minHeight: 120 }}>
          {!detail ? (
            <p style={{ margin: 0, fontSize: 13, color: C.textSub }}>Choose a timesheet to review it.</p>
          ) : (
            <>
              <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
                <h4 style={{ margin: 0, fontSize: 15, color: C.text }}>{detail.user_name}</h4>
                <span style={{ fontSize: 13, color: C.textSub }}>
                  {fmtDay(detail.period_start)} to {fmtDay(detail.period_end, { day: "numeric", month: "short", year: "numeric" })}
                </span>
                <StatusPill C={C} status={detail.status} />
                <span style={{ marginLeft: "auto", fontSize: 15, fontWeight: 700, color: C.text }}>
                  {fmtHours(shown.totals.total_seconds)}
                </span>
              </div>
              <WeekDays C={C} figures={shown} />
              {shown.totals.missing_punches > 0 && (
                <p style={{ margin: "10px 0 0", fontSize: 12.5, color: C.warn }}>
                  {shown.totals.missing_punches} session(s) this week have no clock-out and count no time until an admin sets it.
                </p>
              )}
              {detail.changed_since_submission && (
                <p style={{ margin: "10px 0 0", fontSize: 12.5, color: C.warn }}>
                  The recorded time changed after this week was submitted. Return it so the worker can submit it again.
                </p>
              )}

              {detail.actions.length > 0 && (
                <div style={{ marginTop: 14, display: "grid", gap: 8 }}>
                  {detail.actions.some((a) => NEEDS_REASON.has(a)) && (
                    <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={2} maxLength={1000}
                      aria-label="Reason" placeholder="Reason (required to return, reject or reopen)"
                      style={{ padding: "8px 10px", borderRadius: C.rSm, border: `1px solid ${C.border}`, background: C.surface,
                               color: C.text, fontSize: 13, fontFamily: "inherit", resize: "vertical" }} />
                  )}
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    {detail.actions.map((a) => (
                      <button key={a} disabled={busy} onClick={() => act(a)} style={btn(a === "approve")}>
                        {ACTION_LABEL[a]}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <h5 style={{ margin: "16px 0 0", fontSize: 13, color: C.text }}>Review history</h5>
              <RevisionHistory C={C} revisions={detail.revisions} />
            </>
          )}
        </div>
      </div>
    </section>
  );
}
