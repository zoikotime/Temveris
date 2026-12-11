/**
 * Pure helpers and constants behind the Live Workforce Overview
 * (OverviewLive.jsx). Kept apart from the components so the view file only
 * exports components (React fast refresh) and so the arithmetic can be tested
 * without rendering anything.
 */
import {
  effectiveStatus, computeShiftInfo, fmtTimeIST, istDateKey,
  normEmpType, getStatusCfg,
} from "./adminShared";

// Status colours for the whole Overview: cards, chips, donut, summary, table.
// Temveris's own set, built around iris / amber / ink.
export const OV_COLORS = {
  working:      "#4F46B8",
  on_break:     "#E2A33B",
  not_started:  "#2B7BB3",
  idle:         "#6E6790",
  on_leave:     "#B04A8F",
  absent:       "#D2463F",
  late_pending: "#E07A2E",
  in_meeting:   "#2A9D6F",
  shift_ended:  "#A8A3BF",
  other:        "#CBD5E1",
};

// The four headline cards are solid tiles, each in its own colour.
// fg is the text colour that keeps contrast on that tile.
export const OV_TILES = {
  working:     { from: "#6A61E0", to: "#3B3494", fg: "#FFFFFF" },
  on_break:    { from: "#F2BE5E", to: "#D9922A", fg: "#1E1B3A" },
  not_started: { from: "#3589C4", to: "#1A5683", fg: "#FFFFFF" },
  idle:        { from: "#867EAA", to: "#4F4872", fg: "#FFFFFF" },
  present:     { from: "#6A61E0", to: "#3B3494", fg: "#FFFFFF" },
  absent:      { from: "#E2605A", to: "#A92F29", fg: "#FFFFFF" },
  clocked_out: { from: "#867EAA", to: "#4F4872", fg: "#FFFFFF" },
  on_leave:    { from: "#C463A6", to: "#8A3470", fg: "#FFFFFF" },
};

export const workforcePct = (n, total) =>
  total > 0 ? Math.round(((Number(n) || 0) / total) * 100) : 0;

export const fmtHm = (s) => {
  const v = Math.max(0, Math.floor(Number(s) || 0));
  return `${Math.floor(v / 3600)}h ${String(Math.floor((v % 3600) / 60)).padStart(2, "0")}m`;
};

export const navyFor = (isDark) => (isDark ? "#1F4B7A" : "#26224D");

// A live-update socket can drop for a moment (a network blip, a token
// refresh) and reconnect on its own. Only a drop that lasts this long changes
// the Overview's LIVE badge, so it never flickers between states.
export const LIVE_GRACE_MS = 10000;

// Layout lives in a class sheet so the columns can collapse at narrower
// widths; inline styles cannot carry media queries.
export const OVERVIEW_CSS = `
  .tv-ov-layout { display: grid; grid-template-columns: minmax(0, 1fr) 340px; gap: 20px; align-items: start; }
  .tv-ov-main   { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .tv-ov-side   { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .tv-ov-big    { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
  .tv-ov-small  { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) minmax(0, 1.3fr); gap: 14px; }
  /* Cards never move on hover, only what is inside them. Moving the card
     (translateY) made it flicker when the pointer rested on its bottom edge:
     the card slid out from under the pointer, lost hover, slid back, and
     repeated. The one entrance animation runs once, on load. */
  .tv-ov-card { position: relative; overflow: hidden; isolation: isolate; transition: box-shadow .25s ease, border-color .25s ease; }
  .tv-ov-card > * { position: relative; z-index: 1; }
  .tv-ov-enter { animation: tvOvIn .55s cubic-bezier(.2,.8,.2,1) both; animation-delay: var(--d, 0ms); }
  .tv-ov-go { transition: transform .25s cubic-bezier(.34,1.56,.64,1); }
  .tv-ov-card:hover .tv-ov-go { transform: translateX(4px); }
  .tv-ov-card:active > * { transform: scale(.985); }

  /* Headline tiles: a sheen sweeps across, the watermark icon turns, the
     share ring brightens. */
  .tv-ov-tile::before {
    content: ""; position: absolute; inset: 0; z-index: 0; pointer-events: none; opacity: 0;
    background: linear-gradient(115deg, transparent 20%, rgba(255,255,255,.22) 50%, transparent 80%);
    transform: translateX(-120%);
  }
  .tv-ov-tile:hover::before { animation: tvOvSheen .8s ease forwards; }
  .tv-ov-tile:hover { box-shadow: 0 20px 34px -18px var(--glow); }
  .tv-ov-mark { position: absolute !important; right: -18px; top: 58px; z-index: 0 !important; opacity: .12; transition: transform .5s cubic-bezier(.34,1.56,.64,1), opacity .3s ease; }
  .tv-ov-tile:hover .tv-ov-mark { transform: rotate(-10deg) scale(1.1); opacity: .2; }
  .tv-ov-tile-ic { transition: transform .3s cubic-bezier(.34,1.56,.64,1); }
  .tv-ov-tile:hover .tv-ov-tile-ic { transform: scale(1.1) rotate(-6deg); }
  .tv-ov-ring { animation: tvOvRing 1s cubic-bezier(.2,.8,.2,1) both; animation-delay: calc(var(--d, 0ms) + 150ms); transition: stroke-width .25s ease; }
  .tv-ov-tile:hover .tv-ov-ring { stroke-width: 6; }

  /* Meter cards (On Leave, Absent): the bar fills in, the icon bobs. */
  .tv-ov-meter:hover { border-color: var(--glow) !important; box-shadow: 0 14px 28px -18px var(--glow); }
  .tv-ov-meter-ic { transition: transform .3s cubic-bezier(.34,1.56,.64,1); }
  .tv-ov-meter:hover .tv-ov-meter-ic { transform: translateY(-2px) scale(1.08); }
  .tv-ov-bar { transform-origin: left center; animation: tvOvBar .9s cubic-bezier(.2,.8,.2,1) both; animation-delay: calc(var(--d, 0ms) + 150ms); }

  /* Requires Attention: an ink card whose icon pulses while anyone needs it. */
  .tv-ov-alert:hover { box-shadow: 0 16px 32px -18px rgba(226,163,59,.9); border-color: rgba(226,163,59,.7) !important; }
  .tv-ov-alert[data-hot="true"] .tv-ov-alert-ic::after {
    content: ""; position: absolute; inset: 0; border-radius: 50%;
    animation: tvOvPulse 1.8s ease-out infinite;
  }

  .tv-ov-live-dot { position: relative; }
  .tv-ov-live-dot[data-on="true"]::after {
    content: ""; position: absolute; inset: 0; border-radius: 50%; background: inherit;
    animation: tvOvLive 1.6s ease-out infinite;
  }

  .tv-ov-card:focus-visible, .tv-ov-qa:focus-visible, .tv-ov-chip:focus-visible, .tv-ov-seg:focus-visible {
    outline: 2px solid #4F46B8; outline-offset: 2px;
  }
  .tv-ov-chip, .tv-ov-seg { transition: background .2s ease, border-color .2s ease, color .2s ease, box-shadow .2s ease; }
  .tv-ov-chip:hover, .tv-ov-seg:hover { border-color: #4F46B8 !important; box-shadow: 0 6px 14px -10px rgba(79,70,184,.8); }
  .tv-ov-qa { transition: background .2s ease, border-color .2s ease, box-shadow .25s ease; }
  .tv-ov-qa:hover { background: rgba(79,70,184,.07) !important; border-color: #4F46B8 !important; box-shadow: 0 12px 22px -16px rgba(79,70,184,.9); }
  .tv-ov-qa-ic { transition: transform .3s cubic-bezier(.34,1.56,.64,1); }
  .tv-ov-qa:hover .tv-ov-qa-ic { transform: translateY(-3px) scale(1.08); }
  .tv-ov-sum-row { transition: background .18s ease; border-radius: 10px; }
  .tv-ov-sum-row:hover { background: var(--tv-ov-row-hover); }
  .tv-ov-seg-arc { animation: tvOvArc .9s cubic-bezier(.2,.8,.2,1) both; animation-delay: var(--d, 0ms); }
  /* Analytics KPI row: the card glows in its colour, the icon turns, and the
     "where this leads" hint slides in. */
  .tv-kpi-card { transition: box-shadow .25s ease, border-color .25s ease; }
  .tv-kpi-card:hover { box-shadow: 0 18px 32px -20px var(--kc); border-color: var(--kc) !important; }
  .tv-kpi-card:focus-visible { outline: 2px solid var(--kc); outline-offset: 2px; }
  .tv-kpi-ic { transition: transform .35s cubic-bezier(.34,1.56,.64,1); }
  .tv-kpi-card:hover .tv-kpi-ic { transform: rotate(-12deg) scale(1.1); }
  .tv-kpi-hint { opacity: 0; transform: translateX(6px); transition: opacity .2s ease, transform .25s ease; }
  .tv-kpi-card:hover .tv-kpi-hint, .tv-kpi-card:focus-visible .tv-kpi-hint { opacity: 1; transform: none; }
  .tv-ov-row td { transition: background .15s ease; }
  .tv-ov-row:hover td { background: var(--tv-ov-row-hover); }

  @keyframes tvOvIn    { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: none; } }
  @keyframes tvOvSheen { from { transform: translateX(-120%); opacity: 0; } 30% { opacity: 1; } to { transform: translateX(120%); opacity: 0; } }
  @keyframes tvOvRing  { from { stroke-dashoffset: var(--circ); } }
  @keyframes tvOvBar   { from { transform: scaleX(0); } }
  @keyframes tvOvArc   { from { stroke-dasharray: 0 var(--circ); } }
  @keyframes tvOvPulse { 0% { box-shadow: 0 0 0 0 rgba(226,163,59,.6); } 100% { box-shadow: 0 0 0 14px rgba(226,163,59,0); } }
  @keyframes tvOvLive  { 0% { transform: scale(1); opacity: .7; } 100% { transform: scale(2.6); opacity: 0; } }
  @media (prefers-reduced-motion: reduce) {
    [class*="tv-ov-"], [class*="tv-ov-"]::before, [class*="tv-ov-"]::after, [class*="tv-kpi-"] { animation: none !important; transition: none !important; }
  }
  .tv-ov-table-wrap { overflow-x: auto; }
  /* Below ~1560px the three small cards no longer fit side by side: On Leave
     and Absent share a row and Requires Attention takes the full width. */
  @media (max-width: 1560px) {
    .tv-ov-small { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
    .tv-ov-small > :last-child { grid-column: 1 / -1; }
  }
  @media (max-width: 1440px) {
    .tv-ov-layout { grid-template-columns: minmax(0, 1fr) 300px; }
    .tv-ov-big { gap: 12px; }
    .tv-ov-big .tv-ov-card { padding: 14px !important; }
    .tv-ov-tile-ic { width: 36px !important; height: 36px !important; }
    .tv-ov-big-num { font-size: 30px !important; }
    .tv-ov-big-foot { font-size: 11.5px !important; }
  }
  @media (max-width: 1200px) {
    .tv-ov-layout { grid-template-columns: minmax(0, 1fr); }
    .tv-ov-side   { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); align-items: start; }
  }
  @media (max-width: 1100px) {
    .tv-ov-big   { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .tv-ov-small { grid-template-columns: minmax(0, 1fr); }
    .tv-ov-small > :last-child { grid-column: auto; }
  }
`;

const AVATAR_TONES = [
  ["#DCFCE7", "#166534"], ["#DBEAFE", "#1E40AF"], ["#F3E8FF", "#6B21A8"], ["#FFEDD5", "#9A3412"],
  ["#E0F2FE", "#075985"], ["#FCE7F3", "#9D174D"], ["#FEF9C3", "#854D0E"], ["#CCFBF1", "#115E59"],
];
export const avatarTone = (name = "") => {
  let h = 0;
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) >>> 0;
  return AVATAR_TONES[h % AVATAR_TONES.length];
};

const EMP_TYPE_LABEL = {
  full_time: "Full Time", part_time: "Part Time", temporary: "Temporary",
  casual: "Casual", field: "Field", factory: "Factory",
};

// One row's display values. Status follows the grid card (EmpCard): approved
// leave wins, and a worker past their start without a clock-in reads Absent.
export function rowView(emp, now = new Date()) {
  const shift = computeShiftInfo(emp);
  const raw = effectiveStatus(emp);
  const rawLower = String(raw || "").toLowerCase().replace("_", " ");
  const onLeave = rawLower === "on leave" || rawLower === "leave";
  const display = onLeave ? "on_leave"
    : (shift.phase === "late_pending" || shift.phase === "absent_after_noon") ? "absent"
    : raw;
  const cfg = getStatusCfg(display);
  const key = cfg.key || "";

  const today = !!emp.clock_in_time && istDateKey(emp.clock_in_time) === istDateKey(now);
  const worked = Number(emp.worked_today_seconds) || 0;
  const expected = Number(emp.expected_seconds);

  const rawPct = emp.active_pct != null
    ? Number(emp.active_pct)
    : (worked > 0 ? (100 * (Number(emp.active_today_seconds) || 0)) / worked : 0);
  const activePct = Math.max(0, Math.min(100, Math.round(rawPct)));
  const shownState = ["working", "on_break", "idle"].includes(key);
  // F16 off for this worker: no Active % exists, only "not measured".
  const notMeasured = shownState && emp.input_measured === false;
  const showActive = shownState && !notMeasured;

  const type = normEmpType(emp.employment_type);
  return {
    cfg,
    clockIn: today ? fmtTimeIST(emp.clock_in_time) : null,
    worked: today && worked > 0 ? fmtHm(worked) : null,
    activePct: showActive ? activePct : null,
    notMeasured,
    progress: today && Number.isFinite(expected) && expected > 0
      ? Math.min(100, Math.round((worked / expected) * 100)) : null,
    progressTitle: Number.isFinite(expected) && expected > 0 ? `${fmtHm(worked)} / ${fmtHm(expected)}` : "",
    typeLabel: EMP_TYPE_LABEL[type] || type.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
  };
}

// The donut's slices: every bucket the cards report, plus the rarer states
// only when present, plus "Other" for anything uncounted, so the ring always
// adds up to the total in its centre.
export function distributionRows(counts, total, T = {}) {
  const base = [
    { k: "working",     label: T.working || "Working" },
    { k: "on_break",    label: T.onBreak || "On Break" },
    { k: "not_started", label: T.awaitingClockIn || "Awaiting Clock-In" },
    { k: "idle",        label: T.stoppedWorking || "Stopped Working" },
    { k: "on_leave",    label: T.onLeave || "On Leave" },
    { k: "absent",      label: T.absent || "Absent" },
  ];
  const rare = [
    { k: "late_pending", label: T.lateNotClockedIn || "Late, not clocked in" },
    { k: "in_meeting",   label: T.inMeeting || "In Meeting" },
    { k: "shift_ended",  label: T.shiftEnded || "Shift Ended" },
  ].filter((r) => (Number(counts[r.k]) || 0) > 0);
  const rows = [...base, ...rare].map((r) => ({ ...r, value: Number(counts[r.k]) || 0, color: OV_COLORS[r.k] }));
  const counted = rows.reduce((s, r) => s + r.value, 0);
  if (total > counted) rows.push({ k: "other", label: T.otherStatus || "Other", value: total - counted, color: OV_COLORS.other });
  return rows;
}

// A past date has three disjoint outcomes (clocked-out workers are inside
// Present), with the same "Other" remainder so the ring still adds up.
export function historyDistributionRows(history, total, T = {}) {
  const rows = [
    { k: "present",  label: T.present || "Present",   value: Number(history.present) || 0,  color: OV_COLORS.working },
    { k: "on_leave", label: T.onLeave || "On Leave",  value: Number(history.on_leave) || 0, color: OV_COLORS.on_leave },
    { k: "absent",   label: T.absent || "Absent",     value: Number(history.absent) || 0,   color: OV_COLORS.absent },
  ];
  const counted = rows.reduce((s, r) => s + r.value, 0);
  if (total > counted) rows.push({ k: "other", label: T.otherStatus || "Other", value: total - counted, color: OV_COLORS.other });
  return rows;
}
