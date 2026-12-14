// Small pieces shared by the week panel and the reviewer queue (task 4.5).
import React from "react";
import { fmtDay, fmtHours, STATUS_LABEL, statusColors } from "./timesheetApi";

export function StatusPill({ C, status }) {
  const [fg, bg] = statusColors(C, status);
  return (
    <span style={{ fontSize: 12, fontWeight: 700, color: fg, background: bg, padding: "2px 10px", borderRadius: 999 }}>
      {STATUS_LABEL[status] || status}
    </span>
  );
}

// One line per revision: who submitted, decided or reopened it, and why.
export function RevisionHistory({ C, revisions }) {
  if (!revisions?.length) return null;
  const when = (iso) => (iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "");
  return (
    <ol style={{ margin: "6px 0 0", paddingLeft: 18, fontSize: 12.5, color: C.textSub, lineHeight: 1.6 }}>
      {revisions.map((r) => (
        <li key={r.revision}>
          <strong style={{ color: C.text }}>Revision {r.revision}</strong>
          {r.reopened_at && <> reopened by {r.reopened_by} on {when(r.reopened_at)}: {r.reopen_reason}.</>}
          {r.submitted_at && <> Submitted by {r.submitted_by} on {when(r.submitted_at)}{r.totals ? `, ${fmtHours(r.totals.total_seconds)}` : ""}.</>}
          {r.note && <> Note: {r.note}.</>}
          {r.decision && <> {STATUS_LABEL[r.decision]} by {r.decided_by} on {when(r.decided_at)}{r.decision_reason ? `: ${r.decision_reason}` : ""}.</>}
        </li>
      ))}
    </ol>
  );
}

// The week's days as recorded or as submitted.
export function WeekDays({ C, figures }) {
  if (!figures) return null;
  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(7, minmax(0, 1fr))", gap: 6, marginTop: 12 }}>
      {figures.days.map((d) => (
        <div key={d.date} style={{ border: `1px solid ${C.border}`, borderRadius: C.rSm, padding: "6px 8px", minWidth: 0 }}>
          <div style={{ fontSize: 11.5, color: C.textSub }}>{fmtDay(d.date, { weekday: "short", day: "numeric" })}</div>
          <div style={{ fontSize: 13.5, fontWeight: 700, color: d.total_seconds ? C.text : C.textLight }}>{fmtHours(d.total_seconds)}</div>
          {d.adjustment_seconds > 0 && <div style={{ fontSize: 11, color: C.textSub }}>incl. {fmtHours(d.adjustment_seconds)} added</div>}
          {d.missing_punches > 0 && <div style={{ fontSize: 11, color: C.warn, fontWeight: 600 }}>No clock-out</div>}
        </div>
      ))}
    </div>
  );
}
