/**
 * Task 4.5: the worker submits a finished week and sees the reviewer's reason;
 * the reviewer cannot return a week without saying why.
 */
import React from "react";
import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";

import TimesheetWeek from "../components/timesheets/TimesheetWeek";
import TimesheetApprovals from "../components/timesheets/TimesheetApprovals";

const figures = {
  days: [{ date: "2026-07-06", worked_seconds: 21600, adjustment_seconds: 0, total_seconds: 21600, missing_punches: 0 }],
  totals: { worked_seconds: 21600, adjustment_seconds: 0, total_seconds: 21600, missing_punches: 0 },
};
const week = (over = {}) => ({
  id: 7, user_id: 3, user_name: "Asha", period_start: "2026-07-06", period_end: "2026-07-12",
  status: "draft", revision: 1, locked: false, recorded: figures, submitted: null,
  changed_since_submission: false, can_submit: true, submit_blocker: null,
  next_step: "Not submitted yet.", actions: [], revisions: [], ...over,
});

function mockFetch(routes) {
  const calls = [];
  vi.stubGlobal("fetch", vi.fn(async (url, init = {}) => {
    calls.push({ url, method: init.method || "GET", body: init.body ? JSON.parse(init.body) : null });
    const hit = routes.find(([match]) => url.includes(match));
    return { ok: true, json: async () => (typeof hit[1] === "function" ? hit[1](init) : hit[1]) };
  }));
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

describe("TimesheetWeek", () => {
  it("submits the week with the note and shows the new status", async () => {
    const calls = mockFetch([
      ["/me/submit", week({ status: "submitted", can_submit: false, submitted: figures,
                            next_step: "Submitted. Waiting for a reviewer." })],
      ["/me?week=", week()],
    ]);
    render(<TimesheetWeek day="2026-07-08" />);
    fireEvent.change(await screen.findByLabelText("Note for your reviewer"), { target: { value: "Site visit" } });
    fireEvent.click(screen.getByText("Submit week"));
    expect(await screen.findByText("Submitted. Waiting for a reviewer.")).toBeTruthy();
    const post = calls.find((c) => c.method === "POST");
    expect(post.body).toEqual({ week: "2026-07-08", note: "Site visit" });
  });

  it("shows the reviewer's reason for a returned week", async () => {
    mockFetch([["/me?week=", week({ status: "returned", next_step: "Returned: Tuesday looks short. Ask your admin to correct the time if needed, then submit the week again." })]]);
    render(<TimesheetWeek day="2026-07-08" />);
    expect(await screen.findByText(/Tuesday looks short/)).toBeTruthy();
    expect(screen.getByText("Returned")).toBeTruthy();
  });
});

describe("TimesheetApprovals", () => {
  it("will not return a week without a reason", async () => {
    const pending = week({ status: "submitted", submitted: figures, can_submit: false,
                           actions: ["start_review", "approve", "return", "reject"] });
    const calls = mockFetch([
      ["/7/decision", (init) => week({ ...pending, status: JSON.parse(init.body).decision, actions: ["reopen"] })],
      ["/7", pending],
      ["?status=", [{ id: 7, user_name: "Asha", period_start: "2026-07-06", period_end: "2026-07-12",
                      status: "submitted", revision: 1, totals: figures.totals }]],
    ]);
    render(<TimesheetApprovals />);
    fireEvent.click(await screen.findByText("Asha"));
    fireEvent.click(await screen.findByText("Return to worker"));
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(calls.some((c) => c.method === "POST")).toBe(false);

    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Tuesday looks short" } });
    fireEvent.click(screen.getByText("Return to worker"));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    const post = calls.find((c) => c.method === "POST");
    expect(post.body).toEqual({ decision: "returned", reason: "Tuesday looks short" });
  });
});
