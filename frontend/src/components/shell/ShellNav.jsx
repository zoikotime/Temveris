import React, { useEffect, useRef, useState } from "react";
import { BRAND } from "../../brand";

/**
 * Temveris app sidebar, shared by the admin console and the worker dashboard
 * so both read as one product.
 *
 * One ink column, top to bottom: the Temveris wordmark (or the workspace's
 * own logo), whose name or account it is, an optional call to action, every
 * page under its section heading (the current page is an iris pill), and the
 * account card that opens Profile, Settings and Sign out.
 */
const THEME = {
  light: {
    bg: "linear-gradient(180deg, #26224D 0%, #18152F 100%)",
    menu: "#2B2752",
  },
  dark: {
    bg: "linear-gradient(180deg, #15132A 0%, #0E0C1E 100%)",
    menu: "#1F1C36",
  },
};
const TEXT = "#ECEAF7";
const SUB = "#ABA6CC";
const SECTION = "#8C86B5";
const ICON = "#C9C5E8";
const DIVIDER = "rgba(255,255,255,.10)";
const AMBER = "#E2A33B";

const initials = (name) =>
  (name || "").split(" ").map((w) => w[0]).join("").toUpperCase().slice(0, 2) || "U";

const CSS = `
.tv-shell { scrollbar-width: thin; scrollbar-color: rgba(255,255,255,.22) transparent; }
.tv-shell ::-webkit-scrollbar { width: 6px; }
.tv-shell ::-webkit-scrollbar-thumb { background: rgba(255,255,255,.22); border-radius: 6px; }
.tv-shell button { font-family: inherit; cursor: pointer; border: none; }

/* Page links. The hit area never moves on hover, only what is inside it,
   so the pointer can rest on an edge without the link sliding away. */
.tv-nav-item {
  position: relative; overflow: hidden; isolation: isolate;
  width: 100%; display: flex; align-items: center; gap: 12px;
  padding: 10px 12px; margin-bottom: 2px; border-radius: 10px;
  background: transparent; color: ${TEXT}; font-size: 14px; font-weight: 500; text-align: left;
  transition: background .2s ease, color .2s ease, box-shadow .25s ease;
}
.tv-nav-item > * { position: relative; z-index: 1; }
.tv-nav-item::before {
  content: ""; position: absolute; inset: 0; z-index: 0; pointer-events: none; opacity: 0;
  background: linear-gradient(115deg, transparent 0%, rgba(255,255,255,.12) 50%, transparent 100%);
  transform: translateX(-120%) skewX(-18deg);
}
.tv-nav-item:hover::before { animation: tvNavSheen .7s ease forwards; }
.tv-nav-item[data-active="false"]:hover { background: rgba(255,255,255,.07); color: #FFFFFF; }
.tv-nav-item[data-active="true"] {
  background: linear-gradient(135deg, #6F66D9 0%, #4F46B8 100%); color: #FFFFFF; font-weight: 700;
  box-shadow: 0 8px 20px -10px rgba(111,102,217,.95), inset 0 1px 0 rgba(255,255,255,.18);
  animation: tvNavPick .32s cubic-bezier(.34,1.56,.64,1);
}
.tv-nav-label { flex: 1; min-width: 0; transition: transform .22s cubic-bezier(.34,1.56,.64,1); }
.tv-nav-item:hover .tv-nav-label { transform: translateX(3px); }
.tv-nav-icon { display: inline-flex; transition: transform .28s cubic-bezier(.34,1.56,.64,1); }
.tv-nav-icon svg { transition: stroke .2s ease; }
.tv-nav-item:hover .tv-nav-icon { transform: rotate(-8deg) scale(1.14); }
.tv-nav-item[data-active="false"]:hover .tv-nav-icon svg { stroke: #FFFFFF; }
.tv-nav-item:active .tv-nav-label, .tv-nav-item:active .tv-nav-icon { transform: scale(.97); }

.tv-nav-ripple {
  position: absolute; z-index: 0; width: 14px; height: 14px; border-radius: 50%;
  background: rgba(255,255,255,.3); pointer-events: none; transform: scale(0);
  animation: tvNavRipple .55s ease-out forwards;
}

.tv-nav-cta {
  width: 100%; display: flex; align-items: center; justify-content: center; gap: 8px;
  margin: 4px 0 12px; padding: 10px 12px; border-radius: 10px;
  border: 1.5px solid rgba(255,255,255,.55) !important; background: transparent;
  color: #FFFFFF; font-size: 13.5px; font-weight: 700; letter-spacing: .2px;
  transition: background .2s ease, border-color .2s ease, box-shadow .25s ease;
}
.tv-nav-cta svg { transition: transform .25s cubic-bezier(.34,1.56,.64,1); }
.tv-nav-cta:hover { background: rgba(255,255,255,.08); border-color: #FFFFFF !important; box-shadow: 0 10px 22px -14px rgba(0,0,0,.8); }
.tv-nav-cta:hover svg { transform: translate(2px,-2px); }

.tv-nav-user {
  width: 100%; display: flex; align-items: center; gap: 10px; padding: 8px 6px;
  border-radius: 10px; background: transparent; text-align: left; transition: background .2s ease;
}
.tv-nav-user:hover { background: rgba(255,255,255,.07); }
.tv-nav-avatar { transition: transform .28s cubic-bezier(.34,1.56,.64,1), box-shadow .25s ease; }
.tv-nav-user:hover .tv-nav-avatar { transform: scale(1.07); box-shadow: 0 0 0 3px rgba(111,102,217,.45); }
.tv-nav-menu { animation: tvNavMenu .18s cubic-bezier(.2,.8,.2,1); transform-origin: bottom center; }
.tv-nav-menu-item {
  display: flex; align-items: center; gap: 9px; width: 100%; padding: 9px 10px;
  border-radius: 8px; background: transparent; font-size: 13px; font-weight: 600; text-align: left;
  transition: background .15s ease, padding-left .2s ease;
}
.tv-nav-menu-item:hover { background: rgba(255,255,255,.08); padding-left: 13px; }

.tv-nav-item:focus-visible, .tv-nav-cta:focus-visible, .tv-nav-user:focus-visible,
.tv-nav-menu-item:focus-visible, .tv-nav-home:focus-visible {
  outline: 2px solid ${AMBER}; outline-offset: 1px;
}

@keyframes tvNavSheen  { 0% { transform: translateX(-120%) skewX(-18deg); opacity: 0; } 40% { opacity: 1; } 100% { transform: translateX(220%) skewX(-18deg); opacity: 0; } }
@keyframes tvNavRipple { to { transform: scale(2.8); opacity: 0; } }
@keyframes tvNavPick   { from { transform: scale(.96); opacity: .7; } to { transform: none; opacity: 1; } }
@keyframes tvNavMenu   { from { opacity: 0; transform: translateY(6px) scale(.98); } to { opacity: 1; transform: none; } }

@media (prefers-reduced-motion: reduce) {
  .tv-shell *, .tv-shell *::before { animation: none !important; transition: none !important; }
}
`;

// A short-lived ink drop where the pointer pressed.
const ripple = (e) => {
  const btn = e.currentTarget;
  const rect = btn.getBoundingClientRect();
  const span = document.createElement("span");
  span.className = "tv-nav-ripple";
  span.style.left = `${e.clientX - rect.left - 7}px`;
  span.style.top = `${e.clientY - rect.top - 7}px`;
  btn.appendChild(span);
  setTimeout(() => span.remove(), 600);
};

export default function ShellNav({
  testId,
  sections,          // [{ key, label, items: [{ k, label, icon }] }]
  activeKey,
  onSelect,          // (item) => void
  renderIcon,        // (name, size, colour) => svg
  renderBadge,       // optional (item) => node
  logo,              // optional workspace logo URL
  title,             // workspace or person
  subtitle,
  status,            // optional node under the heading (e.g. clock state)
  cta,               // optional { label, icon, onClick }
  user,              // { name, email }
  menuItems,         // [{ k, label, icon, danger, onClick }]
  onHome,
  isDark,
  accountLabel = "Account menu",
}) {
  const t = isDark ? THEME.dark : THEME.light;
  const [menuOpen, setMenuOpen] = useState(false);
  const accountRef = useRef(null);
  // The workspace's own logo once its admin uploads one; the Temveris logo
  // before that, and also if the uploaded file cannot be loaded.
  const [brokenLogo, setBrokenLogo] = useState(null);
  const ownLogo = logo && logo !== brokenLogo ? logo : null;

  // The account menu closes on a click anywhere outside it, or Escape.
  useEffect(() => {
    if (!menuOpen) return undefined;
    const onDown = (e) => {
      if (accountRef.current && !accountRef.current.contains(e.target)) setMenuOpen(false);
    };
    const onKey = (e) => { if (e.key === "Escape") setMenuOpen(false); };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [menuOpen]);

  return (
    <aside data-testid={testId} className="tv-shell"
      style={{ width: 244, flexShrink: 0, height: "100vh", display: "flex", flexDirection: "column", background: t.bg, color: TEXT }}>
      <style>{CSS}</style>

      {/* ── Brand and whose console this is ── */}
      <div style={{ padding: "20px 16px 14px", display: "flex", flexDirection: "column", alignItems: "center", gap: 6, flexShrink: 0, textAlign: "center" }}>
        {ownLogo ? (
          // An uploaded logo may be dark on transparent, so it sits on a white tile.
          <button type="button" className="tv-nav-home" onClick={onHome} aria-label={`${BRAND.name} home`}
            style={{ background: "#FFFFFF", borderRadius: 12, padding: "6px 10px", display: "inline-flex", maxWidth: "100%" }}>
            <img src={ownLogo} alt="" onError={() => setBrokenLogo(ownLogo)}
              style={{ maxWidth: 176, maxHeight: 56, objectFit: "contain", display: "block" }} />
          </button>
        ) : (
          <button type="button" className="tv-nav-home" onClick={onHome} aria-label={`${BRAND.name} home`}
            style={{ background: "transparent", padding: 0, borderRadius: 8, lineHeight: 0 }}>
            <img src={BRAND.wordmarkWhite} alt="" draggable={false} style={{ width: 176, maxWidth: "100%", height: "auto", display: "block" }} />
          </button>
        )}
        {ownLogo && (
          <p style={{ margin: 0, fontSize: 8.5, fontWeight: 700, letterSpacing: ".6px", textTransform: "uppercase", color: SUB, whiteSpace: "nowrap" }}>
            {BRAND.tagline}
          </p>
        )}
        {title && (
          <p title={title} style={{ margin: "4px 0 0", fontSize: 14, fontWeight: 700, color: "#FFFFFF", maxWidth: "100%", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {title}
          </p>
        )}
        {subtitle && (
          <p title={subtitle} style={{ margin: 0, fontSize: 12, color: SUB, maxWidth: "100%", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {subtitle}
          </p>
        )}
        {status}
      </div>

      {/* ── Every page, under its section ── */}
      <nav aria-label="Pages" style={{ flex: 1, overflowY: "auto", padding: "4px 12px 8px" }}>
        {cta && (
          <button type="button" className="tv-nav-cta" onClick={cta.onClick}>
            {cta.label}
            {cta.icon && renderIcon(cta.icon, 14, "#FFFFFF")}
          </button>
        )}
        {sections.map((s) => (
          <div key={s.key} style={{ marginBottom: 6 }}>
            <p style={{ margin: 0, padding: "12px 12px 6px", fontSize: 11, fontWeight: 700, letterSpacing: "1.6px", textTransform: "uppercase", color: SECTION }}>
              {s.label}
            </p>
            {s.items.map((it) => {
              const on = it.k === activeKey;
              return (
                <button key={it.k} type="button" className="tv-nav-item" data-active={on ? "true" : "false"}
                  aria-current={on ? "page" : undefined}
                  onClick={(e) => { ripple(e); onSelect(it); }}>
                  <span className="tv-nav-icon">{renderIcon(it.icon, 17, on ? "#FFFFFF" : ICON)}</span>
                  <span className="tv-nav-label">{it.label}</span>
                  {renderBadge?.(it)}
                </button>
              );
            })}
          </div>
        ))}
      </nav>

      {/* ── Account ── */}
      <div ref={accountRef} style={{ position: "relative", padding: 12, borderTop: `1px solid ${DIVIDER}`, flexShrink: 0 }}>
        {menuOpen && (
          <div role="menu" className="tv-nav-menu" style={{
            position: "absolute", left: 12, right: 12, bottom: "calc(100% - 4px)", zIndex: 60,
            background: t.menu, border: `1px solid ${DIVIDER}`, borderRadius: 12, padding: 6,
            boxShadow: "0 -14px 32px rgba(0,0,0,.4)", display: "flex", flexDirection: "column",
          }}>
            {menuItems.map((m) => (
              <button key={m.k} type="button" role="menuitem" className="tv-nav-menu-item"
                onClick={() => { setMenuOpen(false); m.onClick(); }}
                style={{ color: m.danger ? "#FCA5A5" : TEXT }}>
                {renderIcon(m.icon, 14, m.danger ? "#FCA5A5" : ICON)}{m.label}
              </button>
            ))}
          </div>
        )}
        <button type="button" className="tv-nav-user" aria-label={accountLabel}
          aria-haspopup="menu" aria-expanded={menuOpen} onClick={() => setMenuOpen((o) => !o)}>
          <span className="tv-nav-avatar" aria-hidden style={{
            width: 36, height: 36, borderRadius: "50%", flexShrink: 0, display: "grid", placeItems: "center",
            background: "linear-gradient(135deg, #6F66D9, #4F46B8)", color: "#FFFFFF", fontWeight: 800, fontSize: 13,
          }}>
            {initials(user?.name)}
          </span>
          <span style={{ flex: 1, minWidth: 0 }}>
            <span style={{ display: "block", fontSize: 13, fontWeight: 700, color: "#FFFFFF", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{user?.name}</span>
            <span style={{ display: "block", fontSize: 11.5, color: SUB, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{user?.email}</span>
          </span>
          <span aria-hidden style={{ display: "inline-flex", transition: "transform .2s ease", transform: menuOpen ? "rotate(180deg)" : "none" }}>
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke={SUB} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M6 9l6 6 6-6" /></svg>
          </span>
        </button>
      </div>
    </aside>
  );
}
