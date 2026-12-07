import React, { useEffect, useRef, useState } from "react";
import { BRAND } from "../../brand";

/**
 * Temveris app navigation, shared by the admin console and the worker
 * dashboard so both read as one product.
 *
 * Two parts:
 *  - the rail: a slim ink strip with the Temveris mark, one jump button per
 *    section (an amber notch marks where you are) and the account avatar;
 *  - the index: a light panel listing every page under plain section
 *    headings, the current page marked with an iris tab.
 * Every page stays one click away; the rail is for orientation and jumping.
 */
const THEME = {
  light: {
    rail: "#1E1B3A", panel: "#FFFFFF", border: "#E7E5F2", text: "#1E1B3A",
    sub: "#6B6880", hover: "#F4F3FB", activeBg: "#EEEDFB", active: "#4F46B8",
    menu: "#FFFFFF", menuText: "#1E1B3A",
  },
  dark: {
    rail: "#0F0D1F", panel: "#17152B", border: "#2A2745", text: "#ECEAF7",
    sub: "#A3A0BC", hover: "#221F3B", activeBg: "rgba(124,116,230,.20)", active: "#C3BFF0",
    menu: "#1F1C36", menuText: "#ECEAF7",
  },
};
const AMBER = "#E2A33B";

const initials = (name) =>
  (name || "").split(" ").map((w) => w[0]).join("").toUpperCase().slice(0, 2) || "U";

const CSS = `
.tv-shell { --tv-amber: ${AMBER}; }
.tv-rail-btn, .tv-rail-mark, .tv-rail-avatar, .tv-item, .tv-menu-item, .tv-cta {
  font-family: inherit; cursor: pointer; border: none;
}
.tv-rail-btn {
  position: relative; width: 40px; height: 40px; border-radius: 10px;
  background: transparent; display: grid; place-items: center;
  transition: background .15s ease;
}
.tv-rail-btn:hover { background: rgba(255,255,255,.08); }
.tv-rail-btn[data-on="true"] { background: rgba(255,255,255,.13); }
.tv-rail-btn[data-on="true"]::before {
  content: ""; position: absolute; left: -12px; top: 9px; bottom: 9px; width: 3px;
  border-radius: 0 3px 3px 0; background: var(--tv-amber);
}
.tv-item {
  position: relative; width: 100%; display: flex; align-items: center; gap: 10px;
  padding: 8px 10px; margin: 1px 0; border-radius: 8px; background: transparent;
  color: var(--tv-sub); font-size: 13.5px; font-weight: 500; text-align: left;
  transition: background .15s ease, color .15s ease;
}
.tv-item:hover { background: var(--tv-hover); color: var(--tv-text); }
.tv-item[data-on="true"] { background: var(--tv-active-bg); color: var(--tv-active); font-weight: 650; }
.tv-item[data-on="true"]::before {
  content: ""; position: absolute; left: -10px; top: 7px; bottom: 7px; width: 3px;
  border-radius: 0 3px 3px 0; background: var(--tv-active);
}
.tv-cta {
  width: 100%; display: flex; align-items: center; justify-content: center; gap: 7px;
  margin-top: 12px; padding: 8px 10px; border-radius: 8px; font-size: 13px; font-weight: 600;
  background: transparent; color: var(--tv-active); box-shadow: inset 0 0 0 1px var(--tv-border);
  transition: background .15s ease;
}
.tv-cta:hover { background: var(--tv-hover); }
.tv-menu-item {
  display: flex; align-items: center; gap: 9px; width: 100%; padding: 9px 10px;
  border-radius: 7px; background: transparent; font-size: 13px; font-weight: 550; text-align: left;
}
.tv-menu-item:hover { background: var(--tv-hover); }
.tv-rail-btn:focus-visible, .tv-rail-mark:focus-visible, .tv-rail-avatar:focus-visible,
.tv-item:focus-visible, .tv-menu-item:focus-visible, .tv-cta:focus-visible {
  outline: 2px solid var(--tv-amber); outline-offset: 2px;
}
.tv-index { scrollbar-width: thin; scrollbar-color: var(--tv-border) transparent; }
@media (prefers-reduced-motion: reduce) {
  .tv-shell *, .tv-shell *::before { transition: none !important; }
}
`;

export default function ShellNav({
  testId,
  sections,          // [{ key, label, icon, items: [{ k, label, icon }] }]
  activeKey,
  onSelect,          // (item) => void
  renderIcon,        // (name, size, colour) => svg
  renderBadge,       // optional (item) => node
  logo,              // optional workspace logo URL
  title,             // panel heading (workspace or person)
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
  const sectionRefs = useRef({});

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

  const here = sections.find((s) => s.items.some((i) => i.k === activeKey))?.key;

  const jump = (key) => {
    const el = sectionRefs.current[key];
    if (!el) return;
    el.scrollIntoView?.({ block: "start", behavior: "smooth" });
    el.querySelector("button")?.focus({ preventScroll: true });
  };

  const vars = {
    "--tv-text": t.text, "--tv-sub": t.sub, "--tv-hover": t.hover,
    "--tv-active": t.active, "--tv-active-bg": t.activeBg, "--tv-border": t.border,
  };

  return (
    <div data-testid={testId} className="tv-shell" style={{ ...vars, display: "flex", height: "100vh", flexShrink: 0 }}>
      <style>{CSS}</style>

      {/* ── Rail ── */}
      <div style={{ width: 64, background: t.rail, display: "flex", flexDirection: "column", alignItems: "center", padding: "16px 0 14px" }}>
        <button type="button" className="tv-rail-mark" onClick={onHome} aria-label={`${BRAND.name} home`}
          style={{ background: "transparent", padding: 0, borderRadius: 10, lineHeight: 0 }}>
          <img src={BRAND.icon} alt="" width={36} height={36} style={{ borderRadius: 10, display: "block" }} draggable={false} />
        </button>

        <nav aria-label="Sections" style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 4, marginTop: 22, flex: 1 }}>
          {sections.map((s) => {
            const on = s.key === here;
            return (
              <button key={s.key} type="button" className="tv-rail-btn" data-on={on ? "true" : "false"}
                aria-label={`Jump to ${s.label}`} title={s.label} onClick={() => jump(s.key)}>
                {renderIcon(s.icon, 18, on ? "#FFFFFF" : "#B7B3D9")}
              </button>
            );
          })}
        </nav>

        <div ref={accountRef} style={{ position: "relative" }}>
          {menuOpen && (
            <div role="menu" style={{
              position: "absolute", left: 52, bottom: 0, zIndex: 60, width: 220,
              background: t.menu, color: t.menuText, borderRadius: 12, padding: 6,
              boxShadow: "0 18px 40px -12px rgba(15,13,31,.45)", border: `1px solid ${t.border}`,
            }}>
              <div style={{ padding: "8px 10px 10px", borderBottom: `1px solid ${t.border}`, marginBottom: 4 }}>
                <div style={{ fontWeight: 700, fontSize: 13, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{user?.name}</div>
                <div style={{ fontSize: 12, color: t.sub, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{user?.email}</div>
              </div>
              {menuItems.map((m) => (
                <button key={m.k} type="button" role="menuitem" className="tv-menu-item"
                  onClick={() => { setMenuOpen(false); m.onClick(); }}
                  style={{ color: m.danger ? "#DC2626" : t.menuText }}>
                  {renderIcon(m.icon, 15, m.danger ? "#DC2626" : t.sub)}{m.label}
                </button>
              ))}
            </div>
          )}
          <button type="button" className="tv-rail-avatar" aria-label={accountLabel}
            aria-haspopup="menu" aria-expanded={menuOpen} onClick={() => setMenuOpen((o) => !o)}
            style={{
              width: 38, height: 38, borderRadius: "50%", background: "#3B3494", color: "#FFFFFF",
              fontWeight: 700, fontSize: 13, boxShadow: `0 0 0 2px ${t.rail}, 0 0 0 3px rgba(255,255,255,.25)`,
            }}>
            {initials(user?.name)}
          </button>
        </div>
      </div>

      {/* ── Index of pages ── */}
      <aside style={{ width: 204, background: t.panel, borderRight: `1px solid ${t.border}`, display: "flex", flexDirection: "column", height: "100vh" }}>
        <div style={{ padding: "18px 16px 14px", borderBottom: `1px solid ${t.border}` }}>
          {logo && (
            <img src={logo} alt="" style={{ maxWidth: 150, maxHeight: 28, objectFit: "contain", display: "block", marginBottom: 10 }} />
          )}
          <p title={title} style={{ margin: 0, fontSize: 15, fontWeight: 700, color: t.text, letterSpacing: "-0.01em", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {title}
          </p>
          {subtitle && (
            <p title={subtitle} style={{ margin: "2px 0 0", fontSize: 12, color: t.sub, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {subtitle}
            </p>
          )}
          {status}
          {cta && (
            <button type="button" className="tv-cta" onClick={cta.onClick}>
              {cta.label}
              {cta.icon && renderIcon(cta.icon, 13, t.active)}
            </button>
          )}
        </div>

        <nav aria-label="Pages" className="tv-index" style={{ flex: 1, overflowY: "auto", padding: "4px 10px 18px" }}>
          {sections.map((s) => (
            <div key={s.key} ref={(el) => { sectionRefs.current[s.key] = el; }} style={{ paddingTop: 14, scrollMarginTop: 8 }}>
              <p style={{ margin: "0 0 4px", padding: "0 10px", fontSize: 12, fontWeight: 600, color: t.sub }}>
                {s.label}
              </p>
              {s.items.map((it) => {
                const on = it.k === activeKey;
                return (
                  <button key={it.k} type="button" className="tv-item" data-on={on ? "true" : "false"}
                    aria-current={on ? "page" : undefined} onClick={() => onSelect(it)}>
                    {renderIcon(it.icon, 16, on ? t.active : t.sub)}
                    <span style={{ flex: 1, minWidth: 0 }}>{it.label}</span>
                    {renderBadge?.(it)}
                  </button>
                );
              })}
            </div>
          ))}
        </nav>
      </aside>
    </div>
  );
}
