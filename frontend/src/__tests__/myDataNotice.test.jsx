/**
 * Task 3.2 (R15): the worker's notice is never invented and there are no
 * privacy switches that do nothing.
 */
import React from "react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";

const get = vi.fn();
vi.mock("../api/axios", () => ({ default: { get: (...a) => get(...a), post: vi.fn(), put: vi.fn() } }));
vi.mock("react-hot-toast", () => ({
  default: Object.assign(vi.fn(), { success: vi.fn(), error: vi.fn() }),
}));
vi.mock("../context/ThemeContext", async () => {
  const { makeC } = await vi.importActual("../context/ThemeContext");
  return { useTheme: () => ({ C: makeC(false), isDark: false }) };
});

import MyDataModule from "../components/MyDataModule";

beforeEach(() => { get.mockReset(); });   // braces: a returned fn would run as cleanup

describe("What's Recorded", () => {
  it("shows an error, not a made-up notice, when the settings do not load", async () => {
    get.mockRejectedValue(new Error("offline"));
    render(<MyDataModule pane="whats-recorded" />);
    expect(await screen.findByText(/Couldn't load what is recorded/)).toBeTruthy();
    expect(screen.queryByText(/every 10 min/)).toBeNull();
    expect(screen.queryByText("Location")).toBeNull();
  });

  it("shows what the server says", async () => {
    get.mockResolvedValue({ data: {
      policy: { name: "Workforce Monitoring Policy", version: "1.0" },
      captures: [{ key: "screenshots", icon: "camera", label: "Screenshots", state: "off",
                   detail: "Off: no screenshots are taken.", who_can_view: [] }],
    } });
    render(<MyDataModule pane="whats-recorded" />);
    await waitFor(() => expect(screen.getByText("Screenshots")).toBeTruthy());
    expect(screen.getByText("Off")).toBeTruthy();
  });
});

describe("Privacy Controls", () => {
  it("offers no switches", () => {
    get.mockReturnValue(new Promise(() => {}));
    render(<MyDataModule pane="privacy-controls" />);
    expect(screen.getByText("What you can change")).toBeTruthy();
    expect(screen.queryAllByRole("switch")).toHaveLength(0);
    expect(screen.queryAllByRole("checkbox")).toHaveLength(0);
  });
});
