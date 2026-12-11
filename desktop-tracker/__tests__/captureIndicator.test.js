/**
 * Task 3.4 (R16; handoff F14 "persistent visible status indicator ... and
 * pause/stop control"; AT14 "pause ... no unauthorized capture/upload").
 *
 * main.js cannot be imported outside Electron, so `recordingNow` is lifted out
 * of the source and run against each state, and the rest is pinned by source.
 */
import { describe, it, expect } from "vitest";
import fs from "fs";
import path from "path";

const MAIN = fs.readFileSync(path.resolve(__dirname, "../main.js"), "utf-8");

function fnSource(name) {
  const start = MAIN.search(new RegExp(`(async\\s+)?function ${name}\\(`));
  expect(start, name).toBeGreaterThan(-1);
  const open = MAIN.indexOf(") {", start) + 2; // past any `= {}` default parameter
  let depth = 0;
  for (let i = open; i < MAIN.length; i++) {
    if (MAIN[i] === "{") depth++;
    else if (MAIN[i] === "}" && --depth === 0) return MAIN.slice(start, i + 1);
  }
  throw new Error(`unbalanced ${name}`);
}

const recordingNow = (state) =>
  new Function(...Object.keys(state), `${fnSource("recordingNow")}; return recordingNow();`)(
    ...Object.values(state),
  );

const base = { isTracking: true, capturePaused: false, screenshotEnabled: false, trackMouse: false, trackKeyboard: false };

describe("recording indicator", () => {
  it("says exactly what is recorded in each state", () => {
    expect(recordingNow({ ...base, isTracking: false, screenshotEnabled: true })).toBe("nothing");
    expect(recordingNow(base)).toBe("work time");
    expect(recordingNow({ ...base, trackKeyboard: true, screenshotEnabled: true })).toBe(
      "work time, keyboard and mouse activity counts, and screenshots",
    );
    expect(recordingNow({ ...base, screenshotEnabled: true, capturePaused: true })).toBe(
      "work time (screenshots and activity paused)",
    );
  });

  it("is what the tray, its tooltip and the start notification show", () => {
    const tray = fnSource("updateTray");
    expect(tray).toContain("label: `Recording: ${recordingNow()}`");
    expect(tray).toContain("setToolTip(`${s.tip} · Recording ${recordingNow()}`)");
    expect(tray).not.toContain("Capture: ON");
    expect(fnSource("startTracking")).toContain("`Recording ${recordingNow()}.`");
  });

  it("refreshes after every settings fetch, success or failure", () => {
    expect(fnSource("fetchAndApplySettings")).toMatch(/finally\s*\{\s*updateTray\(\);\s*\}/);
  });
});

describe("pause control", () => {
  it("is offered in the tray while something beyond work time is recorded", () => {
    const tray = fnSource("updateTray");
    expect(tray).toContain('"Pause screenshots and activity"');
    expect(tray).toContain('"Resume screenshots and activity"');
    expect(tray).toContain("setCapturePaused(!capturePaused)");
  });

  it("stops capture and upload while paused", () => {
    const body = fnSource("captureAndUpload");
    const pause = body.indexOf("if (capturePaused)");
    expect(pause).toBeGreaterThan(-1);
    // Checked before anything is read from the screen or the counters.
    expect(pause).toBeLessThan(body.indexOf("desktopCapturer"));
    expect(pause).toBeLessThan(body.indexOf("keyCountGlobal"));
  });

  it("drops input counted across a pause and is cleared on logout", () => {
    expect(fnSource("setCapturePaused")).toContain("resetActivityCounters();");
    expect(fnSource("clearSession")).toContain("capturePaused = false;");
  });
});

describe("nothing is counted while paused", () => {
  it("every input counter checks the pause", () => {
    expect(fnSource("_onGlobalMousedown")).toContain("!capturePaused");
    expect(fnSource("_onGlobalWheel")).toContain("!capturePaused");
    expect(fnSource("recordGlobalKeydown")).toContain("if (!trackKeyboard || capturePaused) return;");
  });

  it("the cursor is read only while mouse measurement is on and not paused", () => {
    const body = fnSource("startActivityPolling");
    expect(body.match(/getCursorScreenPoint\(\)/g)).toHaveLength(1);
    expect(body.indexOf("if (trackMouse && !capturePaused)")).toBeLessThan(body.indexOf("getCursorScreenPoint()"));
  });
});
