import { BRAND } from "../brand";
import React, { useMemo } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { useLanguage } from "../context/LanguageContext";
import { useTheme } from "../context/ThemeContext";
import { useAuth } from "../context/AuthContext";
import { useWorkspace } from "../context/WorkspaceContext";
import { useEntitlements } from "../context/EntitlementsContext";
import {
  presentationForNav, shouldRenderNav, PRESENTATION,
} from "../entitlements/registry";
import ShellNav from "./shell/ShellNav";

const ICON_PATHS = {
  dashboard:     "M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z M9 22V12h6v10",
  users:         "M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2 M23 21v-2a4 4 0 00-3-3.87 M16 3.13a4 4 0 010 7.75",
  clock:         "M12 22c5.523 0 10-4.477 10-10S17.523 2 12 2 2 6.477 2 12s4.477 10 10 10z M12 6v6l4 2",
  camera:        "M23 19a2 2 0 01-2 2H3a2 2 0 01-2-2V8a2 2 0 012-2h4l2-3h6l2 3h4a2 2 0 012 2z M12 17a4 4 0 100-8 4 4 0 000 8z",
  bar_chart:     "M18 20V10 M12 20V4 M6 20v-6",
  briefcase:     "M20 7H4a2 2 0 00-2 2v10a2 2 0 002 2h16a2 2 0 002-2V9a2 2 0 00-2-2z M16 7V5a2 2 0 00-2-2h-4a2 2 0 00-2 2v2",
  settings:      "M12 15a3 3 0 100-6 3 3 0 000 6z M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 010 2.83 2 2 0 01-2.83 0l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83-2.83l.06-.06A1.65 1.65 0 004.68 15a1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 012.83-2.83l.06.06A1.65 1.65 0 009 4.68a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 2.83l-.06.06A1.65 1.65 0 0019.4 9a1.65 1.65 0 001.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z",
  log_out:       "M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4 M16 17l5-5-5-5 M21 12H9",
  eye:           "M1 12S5 4 12 4s11 8 11 8-4 8-11 8S1 12 1 12z M12 15a3 3 0 100-6 3 3 0 000 6z",
  calendar:      "M3 4h18v18H3z M16 2v4 M8 2v4 M3 10h18",
  tag:           "M20.59 13.41l-7.17 7.17a2 2 0 01-2.83 0L2 12V2h10l8.59 8.59a2 2 0 010 2.82z M7 7h.01",
  activity:      "M22 12h-4l-3 9L9 3l-3 9H2",
  timelapse:     "M12 2a10 10 0 100 20A10 10 0 0012 2z M12 6v6l4 2",
  download:      "M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4 M7 10l5 5 5-5 M12 15V3",
  plus:          "M12 5v14 M5 12h14",
  monitor:       "M2 3h20a1 1 0 011 1v13a1 1 0 01-1 1H2a1 1 0 01-1-1V4a1 1 0 011-1z M8 21h8 M12 17v4",
  dollar:        "M12 1v22 M17 5H9.5a3.5 3.5 0 000 7h5a3.5 3.5 0 010 7H6",
  shield:        "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z",
  link:          "M10 13a5 5 0 007.54.54l3-3a5 5 0 00-7.07-7.07l-1.72 1.71 M14 11a5 5 0 00-7.54-.54l-3 3a5 5 0 007.07 7.07l1.71-1.71",
  chevron_down:  "M6 9l6 6 6-6",
  external:      "M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6 M15 3h6v6 M10 14L21 3",
};

const Icon = ({ n, s = 16, c = "#475467" }) => {
  return (
    <svg width={s} height={s} viewBox="0 0 24 24" fill="none"
      stroke={c} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
      style={{ display: "inline-block", flexShrink: 0 }}>
      {(ICON_PATHS[n] || "").split(" M").map((seg, i) => (
        <path key={i} d={i === 0 ? seg : "M" + seg} />
      ))}
    </svg>
  );
};

const NAV_ITEMS = [
  { section: "OVERVIEW", icon: "dashboard", items: [
    { k: "overview",     icon: "dashboard",  label: "Overview",                 route: "/admin" },
  ]},
  { section: "TEAM MANAGEMENT", icon: "users", items: [
    { k: "myteam",       icon: "users",      label: "Team Directory",           route: "/admin", tab: "myteam" },
    { k: "screenshots",  icon: "camera",     label: "Screenshots",              route: "/admin", tab: "screenshots" },
    { k: "timesheets",   icon: "clock",      label: "Attendance & Timesheets",  route: "/admin", tab: "timesheets" },
    { k: "reports",      icon: "bar_chart",  label: "Reporting",                route: "/admin", tab: "reports" },
    { k: "offboarding",  icon: "shield",     label: "Offboarding",              route: "/admin/offboarding" },
  ]},
  { section: "PRODUCTIVITY", icon: "activity", items: [
    { k: "activitylog",       icon: "activity", label: "Activity Log",          route: "/admin", tab: "activitylog" },
    { k: "appshistory",       icon: "activity", label: "Apps History",          route: "/admin", tab: "appshistory" },
    { k: "browsercategories", icon: "tag",      label: "Website Categories",    route: "/admin", tab: "browsercategories" },
  ]},
  { section: "LEAVE", icon: "calendar", items: [
    { k: "manageleave",   icon: "calendar",  label: "Leave Management", route: "/admin/leave" },
    { k: "leavesummary",  icon: "briefcase", label: "Leave Summary",    route: "/admin", tab: "leavesummary" },
    { k: "manageholiday", icon: "tag",       label: "Public Holidays",  route: "/admin", tab: "manageholiday" },
  ]},
  { section: "FINANCE", icon: "dollar", items: [
    { k: "payroll",      icon: "dollar",     label: "Payroll Calculator", route: "/admin", tab: "payroll" },
    { k: "billing",      icon: "briefcase",  label: "Billing",            route: "/admin", tab: "billing" },
  ]},
  { section: "SYSTEM", icon: "settings", items: [
    { k: "settings",     icon: "settings",   label: "Workspace Settings", route: "/settings" },
  ]},
];

function AdminSidebar({ activeKey }) {
  const navigate = useNavigate();
  const location = useLocation();
  const { isDark } = useTheme();
  const { T } = useLanguage();
  const { user, logout } = useAuth();
  const { workspaceName, workspaceLogo } = useWorkspace();
  // Presentation projection from the backend (SPEC.txt §7). Presentation only —
  // the server remains the sole authority on access; a rendered item is never a
  // grant. `projection` is null until it loads or if the fetch failed, in which
  // case every item renders as today (safe: no server enforcement exists).
  const { projection } = useEntitlements();

  // Memoize label maps so they're not rebuilt on every re-render — the
  // strings only change when the active translation table (T) flips. With
  // React.memo wrapping the export, this means sidebar work is virtually
  // free between language switches.
  const sectionLabelMap = useMemo(() => ({
    OVERVIEW:          T.sectionOverview        || "Overview",
    "TEAM MANAGEMENT": T.sectionTeamManagement  || "Team Management",
    SECURITY:          T.sectionSecurity        || "Security",
    PRODUCTIVITY:      T.sectionProductivity    || "Productivity",
    LEAVE:             T.sectionLeave           || "Leave",
    FINANCE:           T.sectionFinance         || "Finance",
    SYSTEM:            T.sectionSystem          || "System",
  }), [T]);

  const itemLabelMap = useMemo(() => ({
    profile:           T.myProfile              || "My Profile",
    overview:          T.overviewSidebar        || "Overview",
    myteam:            T.teamDirectory          || "Team Directory",
    screenshots:       T.screenshotsSidebar     || "Screenshots",
    timesheets:        T.attendanceTimesheets   || "Attendance & Timesheets",
    reports:           T.reporting              || "Reporting",
    appshistory:       T.appsHistoryNav         || "Apps History",
    browsercategories: T.websiteCategories      || "Website Categories",
    manageleave:       T.leaveManagement        || "Leave Management",
    leavesummary:      T.leaveSummarySidebar    || "Leave Summary",
    manageholiday:     T.publicHolidays         || "Public Holidays",
    applyleave:        T.applyLeaveSidebar      || "Apply Leave",
    payroll:           T.payrollCalculator      || "Payroll Calculator",
    billing:           T.billingSidebar         || "Billing",
    downloadapp:       T.downloadAppSidebar     || "Download App",
    settings:          T.workspaceSettings      || "Workspace Settings",
  }), [T]);

  // Live user from AuthContext; fall back to localStorage on first paint.
  const adminUser = (() => {
    if (user) return { name: user.name || "Admin", email: user.email || "" };
    try {
      const name = localStorage.getItem("name") || localStorage.getItem("user_name") || "Admin";
      const email = localStorage.getItem("email") || localStorage.getItem("user_email") || "";
      return { name, email };
    } catch { return { name: "Admin", email: "" }; }
  })();

  // Determine which key is active based on route or explicit prop. For
  // /admin we honour the ?tab= query so the highlight tracks the visible
  // sub-tab instead of always showing "Overview".
  const getActive = () => {
    if (activeKey) return activeKey;
    const path = location.pathname;
    if (path === "/settings") return "settings";
    if (path === "/admin/leave") return "manageleave";
    if (path.startsWith("/admin/offboarding")) return "offboarding";
    if (path === "/leave") return "applyleave";
    if (path === "/account-settings") return "accountsettings";
    if (path === "/profile") return "profile";
    if (path === "/admin") {
      try {
        const t = new URLSearchParams(location.search).get("tab");
        if (t) return t;
      } catch {}
      return "overview";
    }
    return "overview";
  };

  // Presentation affordance for a nav key: a small badge for LOCK (upgrade),
  // READ_ONLY (view-only) or CONFIGURATION_REQUIRED (setup — never an upsell).
  // Returns null for SHOW / unmapped / not-yet-loaded, so today's look is
  // unchanged for entitled items. Purely decorative; it changes nothing about
  // navigation, which is deliberately left working (no client-side blocking).
  const badge = { fontSize: 9, fontWeight: 700, padding: "1px 6px", borderRadius: 999, whiteSpace: "nowrap", lineHeight: 1.5 };
  const renderBadge = (item) => {
    const p = presentationForNav(item.k, projection);
    if (p === PRESENTATION.LOCK) {
      return <span title="Available on a higher plan" style={{ fontSize: 11 }}>🔒</span>;
    }
    if (p === PRESENTATION.READ_ONLY) {
      return <span title="Read-only" style={{ ...badge, background: "#EEEDFB", color: "#3B3494" }}>RO</span>;
    }
    if (p === PRESENTATION.CONFIGURATION_REQUIRED) {
      return <span title="Setup required" style={{ ...badge, background: "#FEF3C7", color: "#92400E" }}>SET UP</span>;
    }
    return null;
  };

  const handleClick = (item) => {
    const currentTab = new URLSearchParams(location.search).get("tab");
    if (item.tab) {
      // No-op only when we're already on the exact same tab.
      if (location.pathname === item.route && currentTab === item.tab) return;
      navigate(`/admin?tab=${item.tab}`);
    } else if (item.k === "overview") {
      // Always navigate to ?tab=overview so there is always a URL change.
      // navigate("/admin") is a no-op when the URL is already /admin (no tab),
      // which means location.search never changes and the sync useEffect in
      // AdminDashboard never fires — leaving the stale tab state in place.
      if (currentTab === "overview" || (!currentTab && location.pathname === "/admin")) return;
      navigate("/admin?tab=overview");
    } else {
      if (location.pathname === item.route && !currentTab) return;
      navigate(item.route);
    }
  };

  // HIDE removes the item entirely (spec §7). Unmapped items and the
  // load/error fallback keep rendering — see registry.shouldRenderNav.
  const sections = useMemo(() => NAV_ITEMS.map(({ section, icon, items }) => ({
    key: section,
    label: sectionLabelMap[section] || section,
    icon,
    items: items
      .filter((item) => shouldRenderNav(item.k, projection))
      .map((item) => ({ ...item, label: itemLabelMap[item.k] || item.label })),
  })).filter((s) => s.items.length), [sectionLabelMap, itemLabelMap, projection]);

  return (
    <ShellNav
      testId="admin-sidebar"
      sections={sections}
      activeKey={getActive()}
      onSelect={handleClick}
      renderIcon={(n, s, c) => <Icon n={n} s={s} c={c} />}
      renderBadge={renderBadge}
      logo={workspaceLogo || null}
      title={workspaceName || BRAND.name}
      subtitle={T.adminConsole || "Admin console"}
      cta={{ label: T.openMyDashboard || "Open My Dashboard", icon: "external", onClick: () => navigate("/dashboard") }}
      user={adminUser}
      accountLabel={T.accountMenu || "Account menu"}
      menuItems={[
        { k: "profile", label: T.myProfile || "My Profile",             icon: "users",    onClick: () => navigate("/profile") },
        { k: "account", label: T.accountSettings || "Account Settings", icon: "settings", onClick: () => navigate("/account-settings") },
        { k: "signout", label: T.signOut || "Sign Out",                 icon: "log_out",  danger: true,
          onClick: () => { logout({ redirect: false }); navigate("/", { replace: true }); } },
      ]}
      onHome={() => navigate("/admin?tab=overview")}
      isDark={isDark}
    />
  );
}

// Memoized so the sidebar doesn't re-render on every parent state update
// (AdminDashboard alone fires ~5-10 re-renders per minute from polling /
// WebSocket / search input). Theme, language and auth changes still flow
// through their context hooks — only equal-prop renders are skipped.
export default React.memo(AdminSidebar);
