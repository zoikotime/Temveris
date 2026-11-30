/**
 * Compensatory Leave worked dates in the admin review.
 *
 * Time Playback (the timelapse tab) is removed (task 1.3), so a worked date is
 * plain text next to what Temveris recorded on it; no date links anywhere.
 */
import React from "react";
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";

import WorkedDateChips from "../components/leave/WorkedDateChips";

describe("WorkedDateChips", () => {
  it("shows each worked date as plain text, with no Time Playback link", () => {
    render(<WorkedDateChips dates={["2026-09-05", "2026-09-12"]} userId={42} />);
    expect(screen.getByText("2026-09-05")).toBeTruthy();
    expect(screen.getByText("2026-09-12")).toBeTruthy();
    expect(screen.queryAllByRole("link")).toHaveLength(0);
    expect(screen.getByText(/Dates worked \(claimed\) \(2\)/)).toBeTruthy();
  });

  it("shows a malformed date as plain text, not a broken link", () => {
    render(<WorkedDateChips dates={["5th Sept"]} userId={42} />);
    expect(screen.queryByRole("link")).toBeNull();
    expect(screen.getByText("5th Sept")).toBeTruthy();
  });

  it("renders nothing when there are no worked dates", () => {
    const { container } = render(<WorkedDateChips dates={[]} userId={42} />);
    expect(container.innerHTML).toBe("");
  });
});

describe("worked-date evidence in the review modal", () => {
  const EV = [
    { date: "2026-09-05", valid: true, worked_seconds: 27000, adjustment_seconds: 0, sessions: 2,
      first_clock_in: "09:00", last_clock_out: "17:30", still_clocked_in: false, screenshots: 42 },
    { date: "2026-09-06", valid: true, worked_seconds: 0, adjustment_seconds: 0, sessions: 0,
      first_clock_in: null, last_clock_out: null, still_clocked_in: false, screenshots: 0 },
    { date: "2026-09-07", valid: true, worked_seconds: 7200, adjustment_seconds: 7200, sessions: 0,
      first_clock_in: null, last_clock_out: null, still_clocked_in: false, screenshots: 0 },
  ];
  const DATES = EV.map(e => e.date);

  it("shows hours, clock times and screenshots for a worked day", () => {
    render(<WorkedDateChips dates={DATES} userId={42} evidence={EV} />);
    expect(screen.getByText("✅ Worked 7h 30m · 09:00–17:30 · 42 screenshots")).toBeTruthy();
  });

  it("flags a claimed date with nothing recorded", () => {
    render(<WorkedDateChips dates={DATES} userId={42} evidence={EV} />);
    expect(screen.getByText(/No work recorded on this date/)).toBeTruthy();
  });

  it("says when the time comes from a manual adjustment", () => {
    render(<WorkedDateChips dates={DATES} userId={42} evidence={EV} />);
    expect(screen.getByText(/Worked 2h 00m · 0 screenshots · incl\. 2h 00m manual adjustment/)).toBeTruthy();
  });

  it("keeps each date next to its result, with no link", () => {
    render(<WorkedDateChips dates={DATES} userId={42} evidence={EV} />);
    expect(screen.getAllByTestId("worked-date-row")).toHaveLength(3);
    expect(screen.queryAllByRole("link")).toHaveLength(0);
  });

  it("shows a checking state while loading", () => {
    render(<WorkedDateChips dates={DATES} userId={42} loading />);
    expect(screen.getAllByText("Checking records…")).toHaveLength(3);
  });

  it("marks a session that is still open", () => {
    const ev = [{ ...EV[0], still_clocked_in: true }];
    render(<WorkedDateChips dates={[EV[0].date]} userId={42} evidence={ev} />);
    expect(screen.getByText(/09:00–still clocked in/)).toBeTruthy();
  });

  it("falls back to plain dates when evidence is unavailable", () => {
    render(<WorkedDateChips dates={DATES} userId={42} />);
    expect(screen.queryByTestId("worked-date-row")).toBeNull();
    expect(screen.queryAllByRole("link")).toHaveLength(0);
    DATES.forEach(d => expect(screen.getByText(d)).toBeTruthy());
  });
});
