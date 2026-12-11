/**
 * Task 3.6 (F16): a worker whose keyboard and mouse activity is not measured
 * sees "Not measured" in the Activity Log, not zeros that read as idleness.
 */
import React from "react";
import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import ActivityLog from "../components/ActivityLog";

const summary = (input_measured) => ({
  totals: { active_seconds: 0, idle_seconds: 0, screenshots: 2, sessions: 1, breaks: 0,
            mouse_clicks: 0, key_presses: 0 },
  hourly: Array.from({ length: 24 }, (_, hour) => ({ hour, active: 0, idle: 0 })),
  input_measured,
});

function serve(input_measured) {
  global.fetch = vi.fn(async (url) => ({
    ok: true, status: 200,
    json: async () => (String(url).includes("/summary")
      ? summary(input_measured)
      : { events: [], next_cursor: null, has_more: false }),
  }));
}

describe("Activity Log input labels", () => {
  afterEach(() => { vi.restoreAllMocks(); });

  it("says not measured on every input tile and instead of the chart (admin)", async () => {
    serve(false);
    render(<ActivityLog token="t" isAdmin />);
    await waitFor(() => expect(screen.getAllByText("Not measured")).toHaveLength(4));
    expect(screen.getByText("Keyboard and mouse activity is not measured for this worker.")).toBeTruthy();
  });

  it("replaces the hourly chart in the worker's own view", async () => {
    serve(false);
    render(<ActivityLog token="t" />);
    await waitFor(() => screen.getByText("Keyboard and mouse activity is not measured for this worker."));
  });

  it("shows figures when input is measured", async () => {
    serve(true);
    render(<ActivityLog token="t" isAdmin />);
    await waitFor(() => expect(global.fetch).toHaveBeenCalled());
    expect(screen.queryByText("Not measured")).toBeNull();
  });
});
