/**
 * Live Workforce Overview: the top of the admin Overview tab.
 *
 * Presentational only. AdminDashboard owns every number shown here: the
 * canonical status counts (one worker, one bucket, see `statusCounts` there),
 * the WebSocket state, the historical summary when a past date is picked, and
 * the filtered, paged worker list. Nothing in this file fetches.
 *
 * Active Time in the worker table is the same figure the grid cards show
 * (EmpCard / MyTeamTab: the server's `active_pct`, active / worked), so the List
 * and Grid views of one worker always agree.
 */
import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Users, Coffee, Clock, CirclePause, CalendarDays, UserX, TriangleAlert,
  ChevronRight, ChevronDown, UserPlus, CalendarPlus, FileText, Settings,
  Ellipsis, CircleCheck, ChartPie, Zap, Calendar, LayoutGrid, List,
} from "lucide-react";
import { initials } from "./adminShared";
import {
  OV_COLORS, OV_TILES, workforcePct, navyFor, rowView, avatarTone,
  distributionRows, historyDistributionRows, LIVE_GRACE_MS,
} from "./overviewModel";
import { getOrgTimeZone } from "../../lib/orgTime";

const CARD_SHADOW = "0 1px 2px rgba(16,24,40,.06), 0 1px 3px rgba(16,24,40,.04)";

// ── Title row ────────────────────────────────────────────────────────────────

export function OverviewTitle({ C, T, wsStatus, historical, dateLabel }) {
  // The clock ticks inside this component so the minute change re-renders the
  // stamp only, not the dashboard around it.
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const iv = setInterval(() => setNow(new Date()), 30000);
    return () => clearInterval(iv);
  }, []);

  // "live" as soon as the socket connects; "reconnecting" only after it has
  // been down for LIVE_GRACE_MS; "starting" until the first connection.
  const [liveState, setLiveState] = useState(wsStatus === "connected" ? "live" : "starting");
  useEffect(() => {
    const connected = wsStatus === "connected";
    const t = setTimeout(() => setLiveState(connected ? "live" : "reconnecting"), connected ? 0 : LIVE_GRACE_MS);
    return () => clearTimeout(t);
  }, [wsStatus]);

  const stamp = historical
    ? dateLabel
    : now.toLocaleString("en-US", {
        month: "short", day: "numeric", year: "numeric",
        hour: "numeric", minute: "2-digit", hour12: true,
        timeZone: getOrgTimeZone(),
      });
  const live = liveState === "live"
    ? { label: T.liveUpper || "LIVE", color: "#2A9D6F", hint: T.liveUpdatesOn || "Live updates are on." }
    : liveState === "reconnecting"
      ? { label: T.reconnectingUpper || "RECONNECTING", color: "#D97706",
          hint: T.liveUpdatesPaused || "Live updates paused while reconnecting. The figures still refresh every few minutes." }
      : { label: T.liveUpper || "LIVE", color: "#94A3B8", hint: T.liveUpdatesStarting || "Connecting to live updates…" };

  return (
    <div style={{ display: "flex", alignItems: "center", gap: "10px 28px", flexWrap: "wrap" }}>
      <div style={{ minWidth: 0 }}>
        <h1 style={{ fontSize: 30, fontWeight: 800, color: C.text, letterSpacing: "-.6px", lineHeight: 1.15, margin: 0 }}>
          {T.liveWorkforceOverview || "Live Workforce Overview"}
        </h1>
        <p style={{ fontSize: 14.5, color: C.textSub, margin: "6px 0 0" }}>
          {T.liveWorkforceOverviewSub || "Real-time workforce status, attendance, and availability."}
        </p>
      </div>
      <div style={{ display: "flex", alignItems: "center", gap: 14, alignSelf: "flex-start", marginTop: 6 }}>
        {!historical && (
          <>
            <span data-testid="ov-live-pill" data-state={liveState} title={live.hint}
              style={{
                display: "inline-flex", alignItems: "center", gap: 7, padding: "5px 12px",
                borderRadius: 999, background: `${live.color}1F`, color: live.color,
                fontSize: 12, fontWeight: 800, letterSpacing: ".6px",
              }}>
              <span aria-hidden className="tv-ov-live-dot" data-on={liveState === "live" ? "true" : "false"}
                style={{ width: 8, height: 8, borderRadius: "50%", background: live.color }} />
              {live.label}
            </span>
            <span aria-hidden style={{ width: 1, height: 22, background: C.border }} />
          </>
        )}
        <span data-testid="ov-stamp" style={{ display: "inline-flex", alignItems: "center", gap: 8, fontSize: 14, color: C.text, fontWeight: 500, whiteSpace: "nowrap" }}>
          <Calendar size={17} color={C.textSub} aria-hidden />
          {stamp}
        </span>
      </div>
    </div>
  );
}

// ── Stat cards ───────────────────────────────────────────────────────────────

// Counting animations run only where the browser can say whether the person
// asked for reduced motion; anywhere else (and for them) the number is final.
const canAnimate = () =>
  typeof window !== "undefined" && typeof window.matchMedia === "function"
  && !window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// Rolls from the number on screen to the new one: from 0 on load, then from
// the old count to the new one whenever a live update changes it.
function CountUp({ value }) {
  const target = Number(value) || 0;
  const animate = canAnimate();
  const [shown, setShown] = useState(0);
  const shownRef = useRef(0);
  useEffect(() => {
    if (!canAnimate()) return undefined;
    const from = shownRef.current;
    const t0 = performance.now();
    let raf;
    const step = (t) => {
      const p = Math.min(1, (t - t0) / 800);
      const v = Math.round(from + (target - from) * (1 - (1 - p) ** 3));
      shownRef.current = v;
      setShown(v);
      if (p < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [target]);
  return animate ? shown : target;
}

// Share of the workforce as a ring that draws itself in.
function ShareRing({ pct, fg, size = 50, stroke = 5 }) {
  const r = (size - stroke) / 2;
  const circ = 2 * Math.PI * r;
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden style={{ flexShrink: 0, transform: "rotate(-90deg)" }}>
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={fg} strokeOpacity=".22" strokeWidth={stroke} />
      <circle className="tv-ov-ring" cx={size / 2} cy={size / 2} r={r} fill="none" stroke={fg} strokeWidth={stroke}
        strokeLinecap="round" strokeDasharray={circ} strokeDashoffset={circ * (1 - Math.min(100, pct) / 100)}
        style={{ "--circ": circ }} />
    </svg>
  );
}

function BigCard(props) {
  const { T, k, label, val, Icon, total, hint, onClick, testId, index = 0 } = props;
  const pct = workforcePct(val, total);
  const tile = OV_TILES[k] || OV_TILES.working;
  const chip = tile.fg === "#FFFFFF" ? "rgba(255,255,255,.2)" : "rgba(30,27,58,.12)";
  return (
    <button type="button" className="tv-ov-card tv-ov-tile tv-ov-enter" onClick={onClick} data-testid={testId}
      title={hint}
      aria-label={`${label}: ${val}, ${pct}% ${T.ofWorkforce || "of workforce"}`}
      style={{
        "--d": `${index * 70}ms`, "--glow": tile.to,
        background: `linear-gradient(140deg, ${tile.from} 0%, ${tile.to} 100%)`, color: tile.fg,
        border: "none", borderRadius: 18, padding: 18, minHeight: 168, minWidth: 0,
        display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 14,
        textAlign: "left", cursor: "pointer", fontFamily: "inherit",
        boxShadow: `0 10px 22px -16px ${tile.to}`,
      }}>
      <Icon className="tv-ov-mark" size={92} strokeWidth={1.4} color={tile.fg} aria-hidden />
      <span style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 10 }}>
        <span aria-hidden className="tv-ov-tile-ic" style={{
          width: 42, height: 42, borderRadius: 12, background: chip, flexShrink: 0,
          display: "inline-flex", alignItems: "center", justifyContent: "center",
        }}>
          <Icon size={21} color={tile.fg} strokeWidth={2.2} />
        </span>
        <ShareRing pct={pct} fg={tile.fg} />
      </span>
      <span style={{ minWidth: 0 }}>
        <span data-testid={`${testId}-value`} className="tv-ov-big-num"
          style={{ display: "block", fontSize: 38, fontWeight: 800, lineHeight: 1, letterSpacing: "-1.2px", fontVariantNumeric: "tabular-nums" }}>
          <CountUp value={val} />
        </span>
        <span style={{ display: "block", fontSize: 14.5, fontWeight: 700, marginTop: 6, lineHeight: 1.25 }}>{label}</span>
      </span>
      <span className="tv-ov-big-foot" style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, fontSize: 12.5 }}>
        <span data-testid={`${testId}-pct`} style={{ whiteSpace: "nowrap", opacity: .9 }}>
          <strong style={{ fontWeight: 800 }}>{pct}%</strong> {T.ofWorkforce || "of workforce"}
        </span>
        <ChevronRight className="tv-ov-go" size={18} color={tile.fg} aria-hidden />
      </span>
    </button>
  );
}

function SmallCard(props) {
  const { C, T, label, val, color, Icon, total, onClick, testId, index = 0 } = props;
  const pct = workforcePct(val, total);
  return (
    <button type="button" className="tv-ov-card tv-ov-meter tv-ov-enter" onClick={onClick} data-testid={testId}
      aria-label={`${label}: ${val}, ${pct}% ${T.ofWorkforce || "of workforce"}`}
      style={{
        "--d": `${index * 70}ms`, "--glow": color,
        background: C.surface, border: `1px solid ${C.border}`, borderRadius: 16,
        padding: "14px 16px", display: "flex", flexDirection: "column", gap: 10,
        textAlign: "left", cursor: "pointer", fontFamily: "inherit", color: C.text,
        minWidth: 0, boxShadow: CARD_SHADOW,
      }}>
      <span style={{ display: "flex", alignItems: "center", gap: 12 }}>
        <span aria-hidden className="tv-ov-meter-ic" style={{
          width: 38, height: 38, borderRadius: "50%", background: color, flexShrink: 0,
          display: "inline-flex", alignItems: "center", justifyContent: "center", boxShadow: `0 6px 14px -8px ${color}`,
        }}>
          <Icon size={19} color="#FFFFFF" strokeWidth={2.1} />
        </span>
        <span style={{ fontSize: 14.5, fontWeight: 650, flex: "1 1 auto", minWidth: 0, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{label}</span>
        <span data-testid={`${testId}-value`} style={{ fontSize: 28, fontWeight: 800, letterSpacing: "-1px", lineHeight: 1, color, fontVariantNumeric: "tabular-nums", flexShrink: 0 }}>
          <CountUp value={val} />
        </span>
      </span>
      <span aria-hidden style={{ height: 6, borderRadius: 999, background: `${color}22`, overflow: "hidden" }}>
        <span className="tv-ov-bar" style={{ display: "block", height: "100%", width: `${Math.min(100, pct)}%`, background: color, borderRadius: 999 }} />
      </span>
      <span style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
        <span data-testid={`${testId}-pct`} style={{ fontSize: 12, color: C.textSub }}>
          <strong style={{ color, fontWeight: 800 }}>{pct}%</strong> {T.ofWorkforce || "of workforce"}
        </span>
        <ChevronRight className="tv-ov-go" size={16} color={C.textSub} aria-hidden />
      </span>
    </button>
  );
}

function AttentionCard({ T, count, onClick, index = 0 }) {
  const hot = count > 0;
  return (
    <button type="button" className="tv-ov-card tv-ov-alert tv-ov-enter" data-testid="ov-card-attention" data-hot={hot ? "true" : "false"}
      onClick={onClick}
      aria-label={`${T.requiresAttention || "Requires Attention"}: ${count}`}
      style={{
        "--d": `${index * 70}ms`,
        background: "linear-gradient(135deg, #2B2752, #1E1B3A)",
        border: `1px solid ${hot ? "rgba(226,163,59,.45)" : "rgba(255,255,255,.08)"}`, borderRadius: 16,
        padding: "14px 16px", display: "flex", alignItems: "center", gap: 14, textAlign: "left",
        cursor: "pointer", fontFamily: "inherit", color: "#FFFFFF", minWidth: 0,
      }}>
      <span aria-hidden className="tv-ov-alert-ic" style={{
        position: "relative", width: 46, height: 46, borderRadius: "50%", flexShrink: 0,
        background: hot ? "rgba(226,163,59,.18)" : "rgba(255,255,255,.08)",
        display: "inline-flex", alignItems: "center", justifyContent: "center",
      }}>
        <TriangleAlert size={22} color={hot ? "#E2A33B" : "#ABA6CC"} strokeWidth={2} />
      </span>
      <span style={{ flex: 1, minWidth: 0 }}>
        <span style={{ display: "flex", alignItems: "baseline", gap: 14 }}>
          <span style={{ fontSize: 15, fontWeight: 700 }}>{T.requiresAttention || "Requires Attention"}</span>
          <span data-testid="ov-card-attention-value" style={{ fontSize: 26, fontWeight: 800, lineHeight: 1, color: hot ? "#F2BE5E" : "#FFFFFF", fontVariantNumeric: "tabular-nums" }}>
            <CountUp value={count} />
          </span>
        </span>
        <span style={{ display: "block", fontSize: 11.5, color: "rgba(255,255,255,.72)", marginTop: 4, lineHeight: 1.4 }}>
          {T.ovAttentionDesc || "Workers past their start time who haven't clocked in, including today's absences."}
        </span>
      </span>
      <ChevronRight className="tv-ov-go" size={18} color="#ECEAF7" aria-hidden style={{ flexShrink: 0 }} />
    </button>
  );
}

export function OverviewStatCards({ C, T, counts, total, requiresAttention, history, onOpen }) {
  if (history) {
    // A past date: the attendance report's summary, not live states.
    const tot = Number(history.total) || 0;
    const cards = [
      { k: "present",     label: T.present || "Present",              val: history.present ?? 0,     Icon: CircleCheck },
      { k: "absent",      label: T.absent || "Absent",                val: history.absent ?? 0,      Icon: UserX },
      { k: "clocked_out", label: T.clockedOutStatus || "Clocked Out", val: history.clocked_out ?? 0, Icon: CirclePause },
      { k: "on_leave",    label: T.onLeaveStatus || "On Leave",       val: history.on_leave ?? 0,    Icon: CalendarDays },
    ];
    return (
      <div className="tv-ov-big">
        {cards.map((c, i) => (
          <BigCard key={c.k} T={T} {...c} index={i} total={tot} testId={`ov-card-${c.k}`} onClick={() => onOpen(c.k, true)} />
        ))}
      </div>
    );
  }

  const big = [
    { k: "working",     label: T.working || "Working",                   val: counts.working,     Icon: Users,
      hint: T.ovHintWorking || "Clocked in and working right now." },
    { k: "on_break",    label: T.onBreak || "On Break",                  val: counts.on_break,    Icon: Coffee,
      hint: T.ovHintOnBreak || "Clocked in and on a break right now." },
    { k: "not_started", label: T.awaitingClockIn || "Awaiting Clock-In", val: counts.not_started, Icon: Clock,
      hint: T.ovHintAwaiting || "Not clocked in yet today, and not late yet." },
    { k: "idle",        label: T.stoppedWorking || "Stopped Working",    val: counts.idle,        Icon: CirclePause,
      hint: T.ovHintStopped || "Worked earlier today and is not working now." },
  ];
  return (
    <>
      <div className="tv-ov-big">
        {big.map((c, i) => (
          <BigCard key={c.k} T={T} {...c} index={i} total={total} testId={`ov-card-${c.k}`} onClick={() => onOpen(c.k)} />
        ))}
      </div>
      <div className="tv-ov-small">
        <SmallCard C={C} T={T} index={4} label={T.onLeave || "On Leave"} val={counts.on_leave} color={OV_COLORS.on_leave}
          Icon={CalendarDays} total={total} testId="ov-card-on_leave" onClick={() => onOpen("on_leave")} />
        <SmallCard C={C} T={T} index={5} label={T.absent || "Absent"} val={counts.absent} color={OV_COLORS.absent}
          Icon={UserX} total={total} testId="ov-card-absent" onClick={() => onOpen("absent")} />
        <AttentionCard T={T} index={6} count={requiresAttention} onClick={() => onOpen("requires_attention")} />
      </div>
    </>
  );
}

// ── Filter bar ───────────────────────────────────────────────────────────────

function FilterSelect({ C, value, onChange, children, active, label }) {
  return (
    <span style={{ position: "relative", display: "inline-flex" }}>
      <select value={value} onChange={(e) => onChange(e.target.value)} aria-label={label}
        style={{
          appearance: "none", WebkitAppearance: "none", MozAppearance: "none",
          padding: "9px 36px 9px 14px", minWidth: 150, borderRadius: 10,
          border: `1.5px solid ${active ? C.brand : C.border}`, background: C.surface,
          color: C.text, fontSize: 13, fontWeight: active ? 700 : 500, fontFamily: "inherit",
          outline: "none", cursor: "pointer",
        }}>
        {children}
      </select>
      <ChevronDown size={16} color={C.textSub} aria-hidden
        style={{ position: "absolute", right: 12, top: "50%", transform: "translateY(-50%)", pointerEvents: "none" }} />
    </span>
  );
}

export function OverviewFilterBar({
  C, T, isDark, statusTabs, statusFilter, setStatusFilter,
  teams, teamFilter, setTeamFilter, empTypeFilter, setEmpTypeFilter, empTypeCounts,
  viewMode, setViewMode,
}) {
  const navy = navyFor(isDark);
  const views = [
    { k: "grid",     label: T.grid || "Grid",         Icon: LayoutGrid },
    { k: "list",     label: T.list || "List",         Icon: List },
    { k: "timeline", label: T.timeline || "Timeline", Icon: CalendarDays },
  ];
  return (
    <div style={{ background: C.surface, border: `1px solid ${C.border}`, borderRadius: 14, padding: 14, display: "flex", flexDirection: "column", gap: 12, boxShadow: CARD_SHADOW }}>
      <div role="group" aria-label={T.filterByStatus || "Filter by status"} style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        {statusTabs.map((s) => {
          const on = statusFilter === s.k;
          return (
            <button key={s.k} type="button" className="tv-ov-chip" aria-pressed={on}
              onClick={() => setStatusFilter(s.k)}
              style={{
                display: "inline-flex", alignItems: "center", gap: 8, padding: "8px 14px",
                borderRadius: 999, border: `1.5px solid ${on ? navy : C.border}`,
                background: on ? navy : C.surface, color: on ? "#fff" : C.text,
                fontSize: 13, fontWeight: on ? 700 : 500, cursor: "pointer", fontFamily: "inherit",
                whiteSpace: "nowrap",
              }}>
              {s.k !== "all" && <span aria-hidden style={{ width: 8, height: 8, borderRadius: "50%", background: s.dot }} />}
              {s.l.replace(/\s+/g, " ")}
            </button>
          );
        })}
      </div>
      <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
        <FilterSelect C={C} value={teamFilter} onChange={setTeamFilter} active={teamFilter !== "all"} label={T.allTeams || "All Teams"}>
          {teams.map((tm) => <option key={tm} value={tm}>{tm === "all" ? (T.allTeams || "All Teams") : tm}</option>)}
        </FilterSelect>
        <FilterSelect C={C} value={empTypeFilter} onChange={setEmpTypeFilter} active={empTypeFilter !== "all"} label={T.allWorkerTypes || "All Worker Types"}>
          <option value="all">{T.allWorkerTypes || "All Worker Types"}</option>
          <option value="full_time">{T.fullTime || "Full Time"} ({empTypeCounts.full_time})</option>
          <option value="part_time">{T.partTime || "Part Time"} ({empTypeCounts.part_time})</option>
          <option value="temporary">{T.temporary || "Temporary"} ({empTypeCounts.temporary})</option>
          <option value="casual">{T.casual || "Casual"} ({empTypeCounts.casual})</option>
          <option value="archived">{T.archived || "Archived"} ({empTypeCounts.archived})</option>
        </FilterSelect>
        <span style={{ flex: 1 }} />
        <div role="group" aria-label={T.view || "View"} style={{ display: "flex", gap: 6 }}>
          {views.map((v) => {
            const { k, label, Icon } = v;
            const on = viewMode === k;
            return (
              <button key={k} type="button" className="tv-ov-seg" aria-pressed={on} onClick={() => setViewMode(k)}
                style={{
                  display: "inline-flex", alignItems: "center", gap: 7, padding: "8px 14px",
                  borderRadius: 10, border: `1.5px solid ${on ? navy : C.border}`,
                  background: on ? navy : C.surface, color: on ? "#fff" : C.text,
                  fontSize: 13, fontWeight: 600, cursor: "pointer", fontFamily: "inherit",
                }}>
                <Icon size={15} aria-hidden />{label}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}

// ── Worker table (List view) ─────────────────────────────────────────────────

const DASH = "—";

export function OverviewWorkerTable({ C, T, isDark, emps, onView, onEdit, onDelete }) {
  const [menuFor, setMenuFor] = useState(null);
  useEffect(() => {
    if (menuFor == null) return undefined;
    const onDown = (e) => { if (!e.target.closest?.("[data-ov-menu]")) setMenuFor(null); };
    const onKey = (e) => { if (e.key === "Escape") setMenuFor(null); };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onDown); document.removeEventListener("keydown", onKey); };
  }, [menuFor]);

  const now = useMemo(() => new Date(), [emps]); // eslint-disable-line react-hooks/exhaustive-deps
  const rows = useMemo(() => emps.map((e) => ({ emp: e, v: rowView(e, now) })), [emps, now]);

  const th = {
    padding: "12px 12px", textAlign: "left", fontSize: 12.5, fontWeight: 700, color: C.text,
    borderBottom: `1px solid ${C.border}`, background: C.surfaceAlt, lineHeight: 1.25,
  };
  const td = { padding: "12px 12px", fontSize: 13, color: C.text, borderBottom: `1px solid ${C.borderLight}`, whiteSpace: "nowrap" };
  const headers = [
    T.employee || "Employee", T.status || "Status", T.workerType || "Worker Type",
    T.clockInCol || "Clock-In", T.workedToday || "Worked Today", T.active_time || "Active Time",
    T.progress || "Progress",
  ];

  return (
    <div className="tv-ov-table-wrap" data-testid="ov-worker-table"
      style={{
        background: C.surface, border: `1px solid ${C.border}`, borderRadius: 14, boxShadow: CARD_SHADOW,
        "--tv-ov-row-hover": isDark ? C.surfaceAlt : "#F8FAFC",
      }}>
      <table style={{ width: "100%", minWidth: 720, borderCollapse: "collapse" }}>
        <thead>
          <tr>
            {headers.map((h) => <th key={h} scope="col" style={th}>{h}</th>)}
            {/* relative: otherwise the hidden label is placed against the page, escapes
                the clipped shell and leaves empty scroll space under the app */}
            <th scope="col" style={{ ...th, width: 44, position: "relative" }}><span className="sr-only" style={{ position: "absolute", width: 1, height: 1, overflow: "hidden", clip: "rect(0 0 0 0)" }}>{T.actions || "Actions"}</span></th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ emp, v }) => {
            const [abg, afg] = avatarTone(emp.name || "");
            const dot = OV_COLORS[v.cfg.key] || v.cfg.dot;
            return (
              <tr key={emp.id} className="tv-ov-row" style={{ cursor: "pointer" }} onClick={() => onView(emp)}>
                <td style={td}>
                  <div style={{ display: "flex", alignItems: "center", gap: 12, minWidth: 0 }}>
                    <span aria-hidden style={{ width: 36, height: 36, borderRadius: 10, background: abg, color: afg, display: "inline-flex", alignItems: "center", justifyContent: "center", fontWeight: 800, fontSize: 13, flexShrink: 0 }}>
                      {initials(emp.name)}
                    </span>
                    <span style={{ minWidth: 0 }}>
                      <span style={{ display: "block", fontWeight: 700, fontSize: 13.5, overflow: "hidden", textOverflow: "ellipsis", maxWidth: 180 }}>{emp.name}</span>
                      <span style={{ display: "block", fontSize: 12, color: C.textSub, overflow: "hidden", textOverflow: "ellipsis", maxWidth: 180 }}>{emp.designation || emp.email}</span>
                    </span>
                  </div>
                </td>
                <td style={td}>
                  <span data-testid="ov-row-status" style={{
                    display: "inline-flex", alignItems: "center", gap: 6, padding: "4px 10px", borderRadius: 999,
                    background: `${dot}1F`, color: isDark ? dot : C.text, fontSize: 12, fontWeight: 700,
                  }}>
                    <span aria-hidden style={{ width: 7, height: 7, borderRadius: "50%", background: dot }} />
                    {v.cfg.label}
                  </span>
                </td>
                <td style={td}>
                  <span style={{ display: "inline-block", padding: "4px 10px", borderRadius: 8, background: isDark ? C.surfaceAlt : "#F1F5F9", border: `1px solid ${C.border}`, fontSize: 12, fontWeight: 600 }}>
                    {v.typeLabel}
                  </span>
                </td>
                <td style={td}>{v.clockIn || DASH}</td>
                <td style={td}>{v.worked || DASH}</td>
                <td style={td}>{v.activePct != null ? <strong>{v.activePct}%</strong>
                  : v.notMeasured ? (T.inputNotMeasured || "Not measured") : DASH}</td>
                <td style={td} title={v.progressTitle}>
                  {v.progress != null ? (
                    <span style={{ display: "inline-flex", flexDirection: "column", gap: 4, width: 84 }}>
                      <span style={{ fontSize: 12, fontWeight: 700 }}>{v.progress}%</span>
                      <span aria-hidden style={{ height: 6, borderRadius: 999, background: isDark ? "#262626" : "#E5E7EB", overflow: "hidden" }}>
                        <span style={{ display: "block", height: "100%", width: `${v.progress}%`, background: OV_COLORS.working, borderRadius: 999 }} />
                      </span>
                    </span>
                  ) : DASH}
                </td>
                <td style={{ ...td, position: "relative" }} onClick={(e) => e.stopPropagation()}>
                  <span data-ov-menu style={{ position: "relative", display: "inline-flex" }}>
                    <button type="button" aria-label={`${T.actions || "Actions"}: ${emp.name}`} aria-haspopup="menu" aria-expanded={menuFor === emp.id}
                      onClick={() => setMenuFor((m) => (m === emp.id ? null : emp.id))}
                      style={{ width: 32, height: 32, borderRadius: 8, border: "none", background: menuFor === emp.id ? C.bg : "transparent", color: C.text, cursor: "pointer", display: "inline-flex", alignItems: "center", justifyContent: "center" }}>
                      <Ellipsis size={18} aria-hidden />
                    </button>
                    {menuFor === emp.id && (
                      <span role="menu" style={{
                        position: "absolute", right: 0, top: 36, zIndex: 20, minWidth: 150, padding: 6,
                        background: C.surface, border: `1px solid ${C.border}`, borderRadius: 10,
                        boxShadow: "0 12px 32px rgba(16,24,40,.16)", display: "flex", flexDirection: "column",
                      }}>
                        {[
                          { k: "view", label: T.adminDashboardListView || "View", fn: onView, color: C.text },
                          { k: "edit", label: T.adminDashboardListEdit || "Edit", fn: onEdit, color: C.text },
                          { k: "delete", label: T.adminDashboardListDelete || "Delete", fn: onDelete, color: C.red },
                        ].map((a) => (
                          <button key={a.k} type="button" role="menuitem"
                            onClick={() => { setMenuFor(null); a.fn(emp); }}
                            style={{ textAlign: "left", padding: "8px 10px", borderRadius: 6, border: "none", background: "transparent", color: a.color, fontSize: 13, fontWeight: 600, cursor: "pointer", fontFamily: "inherit" }}
                            onMouseEnter={(e) => { e.currentTarget.style.background = C.bg; }}
                            onMouseLeave={(e) => { e.currentTarget.style.background = "transparent"; }}>
                            {a.label}
                          </button>
                        ))}
                      </span>
                    )}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

// ── Right column: summary, distribution, quick actions ───────────────────────

const panel = (C) => ({
  background: C.surface, border: `1px solid ${C.border}`, borderRadius: 16,
  padding: "18px 20px", boxShadow: CARD_SHADOW, minWidth: 0,
});

function PanelTitle(props) {
  const { C, Icon, children } = props;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 12, paddingBottom: 12, borderBottom: `1px solid ${C.borderLight}`, marginBottom: 6 }}>
      <span aria-hidden style={{ width: 36, height: 36, borderRadius: 10, background: `${C.brand}1A`, display: "inline-flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
        <Icon size={19} color={C.brand} strokeWidth={2} />
      </span>
      <h2 style={{ fontSize: 18, fontWeight: 800, color: C.text, margin: 0, letterSpacing: "-.2px" }}>{children}</h2>
    </div>
  );
}

function Donut({ C, T, rows, total, size = 124, stroke = 20 }) {
  const r = (size - stroke) / 2;
  const c = size / 2;
  const circ = 2 * Math.PI * r;
  const live = rows.filter((x) => x.value > 0);
  const sum = live.reduce((s, x) => s + x.value, 0);
  const gap = live.length > 1 ? 2 : 0;
  const segs = live.reduce((acc, x) => {
    const len = sum > 0 ? (x.value / sum) * circ : 0;
    const start = acc.length ? acc[acc.length - 1].end : 0;
    acc.push({ ...x, len, start, end: start + len });
    return acc;
  }, []);
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" style={{ flexShrink: 0 }}
      aria-label={live.map((x) => `${x.label} ${x.value}`).join(", ") || `${total}`}>
      <circle cx={c} cy={c} r={r} fill="none" stroke={C.borderLight} strokeWidth={stroke} />
      {segs.map((s, i) => {
        const visible = Math.max(0, s.len - gap);
        return (
          <circle key={s.k} className="tv-ov-seg-arc" cx={c} cy={c} r={r} fill="none" stroke={s.color} strokeWidth={stroke}
            strokeDasharray={`${visible} ${circ - visible}`} strokeDashoffset={-s.start}
            transform={`rotate(-90 ${c} ${c})`} style={{ "--circ": circ, "--d": `${200 + i * 90}ms` }} />
        );
      })}
      <text x={c} y={c + 2} textAnchor="middle" fontSize="26" fontWeight="800" fill={C.text}>{total}</text>
      <text x={c} y={c + 20} textAnchor="middle" fontSize="12.5" fontWeight="500" fill={C.textSub}>{T.totalWord || "Total"}</text>
    </svg>
  );
}

export function OverviewSidePanel({ C, T, counts, total, history, dateLabel, onAddWorker, onNavigate }) {
  const summaryRows = history
    ? [
        { k: "total",       label: T.totalTeamMembers || "Total Team Members", val: Number(history.total) || 0,   Icon: Users,        color: C.text },
        { k: "present",     label: T.present || "Present",                     val: history.present ?? 0,          Icon: CircleCheck,  color: OV_COLORS.working },
        { k: "on_leave",    label: T.onLeave || "On Leave",                    val: history.on_leave ?? 0,         Icon: CalendarDays, color: OV_COLORS.on_leave },
        { k: "absent",      label: T.absent || "Absent",                       val: history.absent ?? 0,           Icon: UserX,        color: OV_COLORS.absent },
        { k: "clocked_out", label: T.clockedOutStatus || "Clocked Out",        val: history.clocked_out ?? 0,      Icon: CirclePause,  color: OV_COLORS.idle },
      ]
    : [
        { k: "total",    label: T.totalTeamMembers || "Total Team Members", val: total, Icon: Users, color: C.text },
        {
          k: "present",
          label: (counts.in_meeting || 0) > 0
            ? (T.presentWorkingBreakMeeting || "Present (Working, Break, Meeting)")
            : (T.presentWorkingBreak || "Present (Working + On Break)"),
          val: (counts.working || 0) + (counts.on_break || 0) + (counts.in_meeting || 0),
          Icon: CircleCheck, color: OV_COLORS.working,
        },
        { k: "on_leave", label: T.onLeave || "On Leave",               val: counts.on_leave || 0, Icon: CalendarDays, color: OV_COLORS.on_leave },
        { k: "absent",   label: T.absent || "Absent",                  val: counts.absent || 0,   Icon: UserX,        color: OV_COLORS.absent },
        { k: "idle",     label: T.stoppedWorking || "Stopped Working", val: counts.idle || 0,     Icon: CirclePause,  color: OV_COLORS.idle },
      ];

  const distTotal = history ? Number(history.total) || 0 : total;
  const dist = history ? historyDistributionRows(history, distTotal, T) : distributionRows(counts, total, T);

  const actions = [
    { k: "add",      label: T.addWorker || "Add Worker",           Icon: UserPlus,     onClick: onAddWorker },
    { k: "leave",    label: T.requestLeave || "Request Leave",     Icon: CalendarPlus, onClick: () => onNavigate("/leave") },
    { k: "report",   label: T.runReport || "Run Report",           Icon: FileText,     onClick: () => onNavigate("/admin?tab=reports") },
    { k: "policies", label: T.managePolicies || "Manage Policies", Icon: Settings,     onClick: () => onNavigate("/settings/policies") },
  ];

  return (
    <>
      <section style={{ ...panel(C), "--tv-ov-row-hover": C.surfaceAlt }} data-testid="ov-summary">
        <PanelTitle C={C} Icon={CalendarDays}>
          {history ? `${T.summaryWord || "Summary"} · ${dateLabel}` : (T.todaysSummary || "Today's Summary")}
        </PanelTitle>
        {summaryRows.map((r, i) => (
          <div key={r.k} className="tv-ov-sum-row" style={{ display: "flex", alignItems: "center", gap: 12, padding: "8px 8px", margin: "0 -8px", borderBottom: i < summaryRows.length - 1 ? `1px solid ${C.borderLight}` : "none" }}>
            <span aria-hidden style={{ width: 30, height: 30, borderRadius: 9, background: `${r.color}1A`, display: "inline-flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
              <r.Icon size={17} color={r.color} strokeWidth={2} />
            </span>
            <span style={{ flex: 1, fontSize: 13.5, color: C.text }}>{r.label}</span>
            <span data-testid={`ov-summary-${r.k}`} style={{ fontSize: 16, fontWeight: 800, color: C.text }}>{r.val}</span>
          </div>
        ))}
      </section>

      <section style={panel(C)} data-testid="ov-distribution">
        <PanelTitle C={C} Icon={ChartPie}>{T.workforceDistribution || "Workforce Distribution"}</PanelTitle>
        <div style={{ display: "flex", alignItems: "center", gap: 14, flexWrap: "wrap", paddingTop: 8 }}>
          <Donut C={C} T={T} rows={dist} total={distTotal} />
          <div style={{ flex: "1 1 130px", display: "flex", flexDirection: "column", gap: 7, minWidth: 0 }}>
            {dist.map((r) => (
              <div key={r.k} style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12.5, color: C.text }}>
                <span aria-hidden style={{ width: 9, height: 9, borderRadius: "50%", background: r.color, flexShrink: 0 }} />
                <span style={{ flex: 1, minWidth: 0, lineHeight: 1.25 }}>{r.label}</span>
                <span data-testid={`ov-dist-${r.k}`} style={{ whiteSpace: "nowrap" }}>
                  <strong>{r.value}</strong> <span style={{ color: C.textSub }}>({workforcePct(r.value, distTotal)}%)</span>
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section style={panel(C)} data-testid="ov-quick-actions">
        <PanelTitle C={C} Icon={Zap}>{T.quickActions || "Quick Actions"}</PanelTitle>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 8, paddingTop: 8 }}>
          {actions.map((a) => (
            <button key={a.k} type="button" className="tv-ov-qa" onClick={a.onClick}
              style={{
                display: "flex", flexDirection: "column", alignItems: "center", gap: 8,
                padding: "14px 4px", borderRadius: 12, border: `1px solid ${C.border}`,
                background: C.surface, color: C.text, cursor: "pointer", fontFamily: "inherit",
                fontSize: 12, fontWeight: 600, lineHeight: 1.25, textAlign: "center", minWidth: 0,
              }}>
              <span aria-hidden className="tv-ov-qa-ic" style={{ width: 40, height: 40, borderRadius: 12, background: `${C.brand}14`, display: "inline-flex", alignItems: "center", justifyContent: "center" }}>
                <a.Icon size={21} color={C.brand} strokeWidth={1.9} />
              </span>
              {a.label}
            </button>
          ))}
        </div>
      </section>
    </>
  );
}
