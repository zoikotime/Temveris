/**
 * The worker's week (task 4.5): what was recorded, where it stands in review,
 * and what to do next. A finished week is submitted from here; a returned,
 * rejected or reopened week shows the reviewer's reason.
 */
import React, { useCallback, useEffect, useState } from "react";
import { useTheme } from "../../context/ThemeContext";
import { timesheetApi, fmtDay, fmtHours } from "./timesheetApi";
import { StatusPill, RevisionHistory, WeekDays } from "./TimesheetParts";

export default function TimesheetWeek({ day }) {
  const { C } = useTheme();
  const [ts, setTs] = useState(null);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    timesheetApi(`/me?week=${day}`)
      .then((d) => { setTs(d); setError(""); })
      .catch((e) => setError(e.message));
  }, [day]);
  useEffect(() => { load(); }, [load]);

  const submit = async () => {
    setBusy(true);
    try {
      setTs(await timesheetApi("/me/submit", { method: "POST", body: { week: day, note } }));
      setNote("");
      setError("");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  if (!ts) {
    return error ? <p style={{ margin: 0, fontSize: 13, color: C.error }}>{error}</p> : null;
  }
  const shown = ts.submitted || ts.recorded;
  const preparing = ts.status === "draft" || ts.status === "returned";

  return (
    <section aria-label="Week timesheet"
      style={{ background: C.surface, border: `1px solid ${C.border}`, borderRadius: C.r, padding: "16px 20px" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
        <h3 style={{ margin: 0, fontSize: 15, color: C.text }}>
          Week of {fmtDay(ts.period_start)} to {fmtDay(ts.period_end, { day: "numeric", month: "short", year: "numeric" })}
        </h3>
        <StatusPill C={C} status={ts.status} />
        {ts.revision > 1 && <span style={{ fontSize: 12, color: C.textSub }}>Revision {ts.revision}</span>}
        <span style={{ marginLeft: "auto", fontSize: 15, fontWeight: 700, color: C.text }}>
          {fmtHours(shown.totals.total_seconds)}
        </span>
      </div>
      <p style={{ margin: "6px 0 0", fontSize: 13, color: C.textSub }}>{ts.next_step}</p>

      <WeekDays C={C} figures={shown} />

      {ts.changed_since_submission && (
        <p style={{ margin: "10px 0 0", fontSize: 12.5, color: C.warn }}>
          Your recorded time changed after you submitted this week, so a reviewer will return it for you to submit again.
        </p>
      )}

      {ts.can_submit ? (
        <div style={{ display: "flex", gap: 8, marginTop: 12, flexWrap: "wrap", alignItems: "center" }}>
          <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={500}
            placeholder="Note for your reviewer (optional)" aria-label="Note for your reviewer"
            style={{ flex: "1 1 240px", padding: "8px 10px", borderRadius: C.rSm, border: `1px solid ${C.border}`,
                     background: C.surface, color: C.text, fontSize: 13, fontFamily: "inherit" }} />
          <button onClick={submit} disabled={busy}
            style={{ padding: "8px 18px", borderRadius: C.rSm, border: "none", background: C.brand, color: "#fff",
                     fontWeight: 700, fontSize: 13, cursor: "pointer", fontFamily: "inherit", opacity: busy ? 0.6 : 1 }}>
            {busy ? "Submitting…" : "Submit week"}
          </button>
        </div>
      ) : preparing && ts.submit_blocker ? (
        <p style={{ margin: "10px 0 0", fontSize: 12.5, color: C.textSub }}>{ts.submit_blocker}</p>
      ) : null}

      {error && <p style={{ margin: "10px 0 0", fontSize: 12.5, color: C.error }}>{error}</p>}

      {ts.revisions.length > 0 && (
        <details style={{ marginTop: 12 }}>
          <summary style={{ cursor: "pointer", fontSize: 12.5, color: C.brand, fontWeight: 600 }}>Review history</summary>
          <RevisionHistory C={C} revisions={ts.revisions} />
        </details>
      )}
    </section>
  );
}
