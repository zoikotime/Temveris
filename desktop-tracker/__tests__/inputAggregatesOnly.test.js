/**
 * Task 3.6 (X10, X11; AT16 "only aggregate data persists/transmits; no raw
 * keys, coordinates, sequences, typing profiles in logs/payloads/storage").
 *
 * main.js cannot be imported outside Electron, so its source is pinned: a key
 * code or a cursor position is only ever compared, never kept, logged or sent.
 */
import { describe, it, expect } from "vitest";
import fs from "fs";
import path from "path";

const MAIN = fs.readFileSync(path.resolve(__dirname, "../main.js"), "utf-8");
const lines = (re) => MAIN.split("\n").filter((l) => re.test(l) && !/^\s*\/\//.test(l)).map((l) => l.trim());

describe("only aggregates leave the agent", () => {
  it("the upload payload has exactly these fields", () => {
    const body = MAIN.match(/const payload = \{([\s\S]*?)\n  \};/)[1];
    const fields = [...body.matchAll(/^\s+([a-z_]+):/gm)].map((m) => m[1]);
    expect(fields).toEqual([
      "image", "timestamp", "mouse_clicks", "mouse_moves", "mouse_scrolls", "key_presses",
      "active_seconds", "interval_seconds", "idle_seconds", "is_idle", "hook_active",
      "blur_requested", "blur_applied", "tracker_version", "os_version",
    ]);
  });

  it("a key code is only compared, to skip modifier keys (X10)", () => {
    expect(lines(/\bkeycode\b/)).toEqual([
      "function isModifierOnlyKey(keycode) {",
      "return !keycode || MODIFIER_KEYCODES.has(keycode);",
      "if (isModifierOnlyKey(e.keycode)) return;",
    ]);
    expect(MAIN).not.toMatch(/\bkeychar\b|\brawcode\b/);
    // The app window's own key events: compared to skip modifiers and block
    // the developer tools, never stored.
    for (const l of lines(/input\.key\b/)) expect(l).toMatch(/input\.key === "|String\(input\.key \|\| ""\)/);
  });

  it("a cursor position is only compared, to count moves (X11)", () => {
    expect(lines(/\bpos\.[xy]\b/)).toEqual([
      "if (lastMousePos && (pos.x !== lastMousePos.x || pos.y !== lastMousePos.y)) {",
    ]);
    // lastMousePos is declared once and used only inside the poll.
    const uses = lines(/\blastMousePos\b/);
    expect(uses.filter((l) => !/^let lastMousePos\b/.test(l)).every((l) => /lastMousePos( = (pos|null);|\.[xy]| &&)/.test(l))).toBe(true);
  });

  it("no log line prints a key, a key code or a position", () => {
    for (const l of lines(/console\.(log|warn|error|info|debug)\(/)) {
      expect(l).not.toMatch(/keycode|input\.key|\bpos\b|lastMousePos/);
    }
  });
});
