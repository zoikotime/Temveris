/**
 * Audit & Compliance timeline (task 5.1): each event shows its decision, record
 * version, reason and policy, read from the audit row's evidence fields.
 */
import React from "react";
import { describe, it, expect, vi } from "vitest";
import { render, screen, configure } from "@testing-library/react";

configure({ asyncUtilTimeout: 5000 });
vi.setConfig({ testTimeout: 20000 });

const api = vi.hoisted(() => ({ wsGet: vi.fn(), wsSend: vi.fn() }));
vi.mock("../components/workspace/_api", () => api);

import { AuditComplianceTab } from "../components/workspace/WorkspaceSettingsTabs";

const EVENTS = [
  { id: "EVT-000230", occurred_at: "2026-12-15T04:00:00Z", actor: "Demo Admin", role: "Admin",
    event: "LeaveRejected", object: "LeaveRequest", risk: "Low",
    outcome: "rejected", record_version: 2, reason: "Team is short that day",
    policy_version: "effective 2026-01-01" },
  { id: "EVT-000231", occurred_at: "2026-12-15T04:01:00Z", actor: "Demo Admin", role: "Admin",
    event: "UserLogin", object: "User", risk: "Info" },
];

describe("audit timeline decision column", () => {
  it("shows outcome, revision, reason and policy, and a dash when there is no decision", async () => {
    api.wsGet.mockImplementation(async (path) =>
      path.startsWith("/api/workspace/audit/events") ? { events: EVENTS, actors: [], total: 2 } : {});
    render(<AuditComplianceTab isAdmin showToast={() => {}} />);
    expect(await screen.findByText("Rejected, revision 2")).toBeTruthy();
    expect(screen.getByText("Team is short that day")).toBeTruthy();
    expect(screen.getByText("Policy effective 2026-01-01")).toBeTruthy();
    const login = screen.getByText("UserLogin").closest("tr");
    expect(login.textContent).toContain("—");
  });
});
