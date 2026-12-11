/**
 * Task 3.5 (R30): one worker's day in the Screenshots tab shows where stills
 * are missing or were deleted, on the workspace clock.
 */
import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";

vi.mock("../components/admin/AuthImage", () => ({ default: () => <span>img</span> }));

import ScreenshotsTab from "../components/admin/ScreenshotsTab";
import { setOrgTimeZone, fmtTime } from "../lib/orgTime";

const shot = (id, hhmm) => ({
  id, user_id: 7, employee_name: "Asha", timestamp: `2026-12-10T${hhmm}:00Z`,
  file_url: `/api/screenshots/${id}/image`, mouse_clicks: 0, key_presses: 0, is_active: true,
});
const DAY = [shot(1, "04:00"), shot(2, "04:10"), shot(3, "04:20"), shot(4, "06:00"), shot(5, "06:10")];

const props = (over = {}) => ({
  C: { border: "#ddd", surface: "#fff", bg: "#fafafa", text: "#111", textSub: "#555", textLight: "#999",
       brand: "#00f", brandBg: "#eef", brandBdr: "#99f", red: "#f00", rSm: 6 },
  T: {}, isDark: false, Icon: () => null, initials: () => "A", fmtTimeIST: fmtTime,
  effectiveStatus: () => "working", employees: [{ id: 7, name: "Asha" }], token: "t",
  showToast: vi.fn(), fetchScreenshots: vi.fn(), screenshotData: DAY, ssLoading: false,
  ssBlurImages: false, ssShowIdle: true, setSsShowIdle: vi.fn(), ssSort: "oldest", setSsSort: vi.fn(),
  ssActivityFilter: "all", setSsActivityFilter: vi.fn(), ssDateFilter: "2026-12-10",
  setSsDateFilter: vi.fn(), ssEmpSearch: "", setSsEmpSearch: vi.fn(), ssSelectedUser: 7,
  setSsSelectedUser: vi.fn(), ssSelectedIds: new Set(), setSsSelectedIds: vi.fn(), setLightboxUrl: vi.fn(),
  ...over,
});

describe("Screenshots playback markers", () => {
  beforeEach(() => {
    setOrgTimeZone("Asia/Kolkata");
    global.fetch = vi.fn(async () => ({ ok: true, json: async () => [{ id: 9, timestamp: "2026-12-10T04:15:00Z" }] }));
  });
  afterEach(() => { vi.restoreAllMocks(); });

  it("marks the gap and the deleted still in Kolkata time", async () => {
    render(<ScreenshotsTab {...props()} />);
    expect(screen.getByText(`No screenshots from ${fmtTime("2026-12-10T04:20:00Z")} to ${fmtTime("2026-12-10T06:00:00Z")}`)).toBeTruthy();
    await waitFor(() => screen.getByText(`Screenshot taken at ${fmtTime("2026-12-10T04:15:00Z")} was deleted by an admin`));
    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/screenshots/deleted?user_id=7&date=2026-12-10"), expect.anything());
    expect(screen.getByText("Kolkata time")).toBeTruthy();
  });

  it("shows no gap markers while the activity filter hides stills", () => {
    render(<ScreenshotsTab {...props({ ssActivityFilter: "active" })} />);
    expect(screen.queryByText(/No screenshots from/)).toBeNull();
  });
});
