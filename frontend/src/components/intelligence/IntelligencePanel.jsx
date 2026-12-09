/**
 * IntelligencePanel.jsx — Workforce Intelligence view.
 *
 * Mounts inside the admin EmpDetailPanel as the "Intelligence" tab and
 * consumes /api/intelligence/burnout to render the BurnoutMeter
 * (explainable burnout signals + 0..1 gauge).
 *
 * All visuals are theme-aware — they read `C` + `isDark` from useTheme()
 * so navy/emerald + DM Sans match the rest of the dashboard. Glassmorphism
 * adapts: light = white/65% + navy hairline; dark = midnight/65% + brand glow.
 */
import React, { useEffect, useMemo, useState } from "react";
import { API_BASE } from "../../config";
import { useTheme } from "../../context/ThemeContext";

// ─── shared glass + chip primitives ──────────────────────────────────
function useGlassStyle() {
  const { C, isDark } = useTheme();
  return useMemo(() => ({
    base: {
      position: "relative",
      borderRadius: 16,
      padding: "18px 20px",
      background: isDark
        ? "linear-gradient(135deg, rgba(26,31,46,0.78) 0%, rgba(17,21,32,0.78) 100%)"
        : "linear-gradient(135deg, rgba(255,255,255,0.86) 0%, rgba(240,247,253,0.82) 100%)",
      backdropFilter: "blur(20px) saturate(140%)",
      WebkitBackdropFilter: "blur(20px) saturate(140%)",
      border: isDark
        ? "1px solid rgba(42,157,111,0.18)"
        : "1px solid rgba(79,70,184,0.10)",
      boxShadow: isDark
        ? "0 1px 0 rgba(255,255,255,0.04) inset, 0 14px 40px rgba(0,0,0,0.32)"
        : "0 1px 0 rgba(255,255,255,0.9) inset, 0 14px 36px rgba(79,70,184,0.10)",
      overflow: "hidden",
    },
    accent: {
      base: C.brandAccent || "#2A9D6F",
      ring: isDark
        ? "0 0 0 1px rgba(42,157,111,0.35), 0 0 24px rgba(42,157,111,0.18)"
        : "0 0 0 1px rgba(42,157,111,0.30), 0 0 18px rgba(42,157,111,0.15)",
    },
    headerLabel: {
      fontSize: 10,
      letterSpacing: "1.4px",
      textTransform: "uppercase",
      color: isDark ? "rgba(255,255,255,0.55)" : "rgba(79,70,184,0.7)",
      fontWeight: 700,
    },
  }), [C, isDark]);
}

const burnoutColor = (band) => {
  if (band === "high")     return { fg: "#d6675c", bg: "rgba(214,103,92,0.14)", glow: "rgba(214,103,92,0.4)", label: "High" };
  if (band === "moderate") return { fg: "#d6a55c", bg: "rgba(214,165,92,0.14)", glow: "rgba(214,165,92,0.4)", label: "Moderate" };
  return                          { fg: "#2A9D6F", bg: "rgba(42,157,111,0.14)", glow: "rgba(42,157,111,0.4)", label: "Low" };
};

function Metric({ label, value, color }) {
  const { C, isDark } = useTheme();
  return (
    <div style={{
      borderRadius: 10, padding: "10px 12px",
      background: isDark ? "rgba(255,255,255,0.04)" : "rgba(79,70,184,0.04)",
      border: isDark ? "1px solid rgba(255,255,255,0.06)" : "1px solid rgba(79,70,184,0.07)",
    }}>
      <div style={{ fontSize: 9, fontWeight: 700, letterSpacing: "0.8px",
                    color: isDark ? "rgba(255,255,255,0.50)" : "rgba(79,70,184,0.55)", textTransform: "uppercase" }}>{label}</div>
      <div style={{ marginTop: 4, fontSize: 18, fontWeight: 800, color: color || C.text, fontVariantNumeric: "tabular-nums" }}>{value}</div>
    </div>
  );
}

// ─── Burnout Meter ───────────────────────────────────────────────────
function BurnoutMeter({ data, isDark }) {
  const glass = useGlassStyle();
  const { C } = useTheme();
  if (!data) {
    return (
      <div style={glass.base}>
        <div style={glass.headerLabel}>Burnout Signals</div>
        <div style={{ marginTop: 10, fontSize: 13, color: C.textSub }}>Computing…</div>
      </div>
    );
  }
  const band = burnoutColor(data.risk_band || "low");
  const pct = Math.round((data.risk_score || 0) * 100);

  return (
    <div style={glass.base}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 10 }}>
        <div style={glass.headerLabel}>Burnout Signals · last {data.period_days || 7}d</div>
        <span style={{
          fontSize: 10, fontWeight: 800, letterSpacing: "0.6px", textTransform: "uppercase",
          padding: "3px 9px", borderRadius: 99, color: band.fg, background: band.bg,
          boxShadow: `0 0 14px ${band.glow}`,
        }}>{band.label} risk</span>
      </div>

      {/* Gauge */}
      <div style={{ position: "relative", height: 10, borderRadius: 99,
                    background: isDark ? "rgba(255,255,255,0.06)" : "rgba(79,70,184,0.06)", overflow: "hidden" }}>
        <div style={{
          position: "absolute", left: 0, top: 0, bottom: 0,
          width: `${pct}%`,
          background: `linear-gradient(90deg, #2A9D6F 0%, #d6a55c 60%, #d6675c 100%)`,
          boxShadow: `0 0 14px ${band.glow}`,
          transition: "width .6s ease",
        }} />
      </div>
      <div style={{ marginTop: 6, fontSize: 11, color: C.textSub, fontVariantNumeric: "tabular-nums",
                    display: "flex", justifyContent: "space-between" }}>
        <span>0</span><span style={{ fontWeight: 800, color: band.fg }}>{pct}</span><span>100</span>
      </div>

      {/* Signal list */}
      <div style={{ marginTop: 14, display: "flex", flexDirection: "column", gap: 8 }}>
        {(data.signals || []).length === 0 && (
          <div style={{ fontSize: 12, color: C.textSub }}>
            No elevated burnout signals in this window — healthy pace.
          </div>
        )}
        {(data.signals || []).map((s, i) => (
          <div key={i} style={{
            display: "flex", alignItems: "center", gap: 10,
            padding: "10px 12px", borderRadius: 10,
            background: isDark ? "rgba(255,255,255,0.03)" : "rgba(79,70,184,0.03)",
            border: isDark ? "1px solid rgba(255,255,255,0.05)" : "1px solid rgba(79,70,184,0.07)",
          }}>
            <span style={{ width: 32, height: 32, borderRadius: 8, flexShrink: 0,
              display: "grid", placeItems: "center", fontWeight: 800, fontSize: 11,
              color: band.fg, background: band.bg, boxShadow: `0 0 10px ${band.glow}` }}>
              {Math.round((s.severity || 0) * 100)}
            </span>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: C.text }}>
                {s.kind.replace(/_/g, " ")}
              </div>
              <div style={{ fontSize: 11, color: C.textSub, marginTop: 2 }}>{s.reason}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Metric strip */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 8, marginTop: 14 }}>
        <Metric label="Clocked"      value={`${data.metrics?.total_clocked_hours ?? 0}h`} />
        <Metric label="Late-night"   value={`${Math.round((data.metrics?.late_night_minutes || 0) / 60 * 10) / 10}h`} />
        <Metric label="Weekend"      value={`${data.metrics?.weekend_hours ?? 0}h`} />
      </div>
    </div>
  );
}

// ─── Main Panel ──────────────────────────────────────────────────────
export default function IntelligencePanel({ emp }) {
  const { isDark } = useTheme();
  const [burnout, setBurnout] = useState(null);
  const userId = emp?.id;

  useEffect(() => {
    if (!userId) return;
    const tok = localStorage.getItem("token") || localStorage.getItem("tv_token");
    if (!tok) return;
    fetch(`${API_BASE}/api/intelligence/burnout?user_id=${userId}&period_days=7`, { headers: { Authorization: `Bearer ${tok}` } })
      .then(r => r.ok ? r.json() : null)
      .then(setBurnout)
      .catch(() => {});
  }, [userId]);

  return <BurnoutMeter data={burnout} isDark={isDark} />;
}
