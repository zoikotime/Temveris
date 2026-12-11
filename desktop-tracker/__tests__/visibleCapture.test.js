/**
 * Task 1.8 (R23, R14): no hidden start-at-login, no camera/microphone/location
 * for the web view, and capture never starts silently.
 *
 * main.js cannot be imported outside Electron (top-level app.* side effects),
 * so, like pollStatus.test.js, these tests pin the real main.js SOURCE.
 */
import { describe, it, expect } from "vitest";
import fs from "fs";
import path from "path";

const MAIN = fs.readFileSync(path.resolve(__dirname, "../main.js"), "utf-8");

function fnBody(name) {
  const start = MAIN.search(new RegExp(`(async\\s+)?function ${name}\\(`));
  expect(start, name).toBeGreaterThan(-1);
  const open = MAIN.indexOf("{", start);
  let depth = 0;
  for (let i = open; i < MAIN.length; i++) {
    if (MAIN[i] === "{") depth++;
    else if (MAIN[i] === "}" && --depth === 0) return MAIN.slice(open, i + 1);
  }
  throw new Error(`unbalanced ${name}`);
}

describe("start at login", () => {
  it("is never hidden or forced on", () => {
    expect(MAIN).not.toMatch(/isHidden\s*:\s*true/);
    expect(MAIN).not.toMatch(/new AutoLaunch\([^)]*\)\.enable\(\)/);
  });

  it("is off unless the worker turned it on, and startup removes an old entry", () => {
    expect(fnBody("startAtLoginEnabled")).toContain("readPrefs().startAtLogin === true");
    expect(MAIN).toContain(
      "(startAtLoginEnabled() ? autoLauncher.enable() : autoLauncher.disable()).catch(() => {});",
    );
  });

  it("is a tray checkbox the worker controls, saved on this device", () => {
    expect(MAIN).toMatch(/label: "Start at login",\s*type: "checkbox",\s*checked: startAtLoginEnabled\(\),\s*click: \(item\) => setStartAtLogin\(item\.checked\)/);
    expect(fnBody("setStartAtLogin")).toContain("fs.writeFileSync(PREFS_FILE");
  });
});

describe("web permissions", () => {
  const allowed = new Set(
    JSON.parse(MAIN.match(/ALLOWED_WEB_PERMISSIONS = new Set\((\[[^\]]*\])\)/)[1]),
  );

  it.each(["media", "geolocation", "camera", "microphone", "display-capture"])(
    "denies %s", (permission) => {
      expect(allowed.has(permission)).toBe(false);
    },
  );

  it("handles both requests and checks with the allowlist", () => {
    const body = fnBody("installPermissionPolicy");
    expect(body).toContain("setPermissionRequestHandler");
    expect(body).toContain("setPermissionCheckHandler");
  });

  it("is installed before the first window exists", () => {
    const ready = MAIN.slice(MAIN.indexOf("app.whenReady().then(() => {"));
    expect(ready.indexOf("installPermissionPolicy();")).toBeGreaterThan(-1);
    expect(ready.indexOf("installPermissionPolicy();")).toBeLessThan(ready.indexOf("createWindow();"));
  });
});

describe("capture is visible", () => {
  it("every start notifies the worker and updates the tray", () => {
    const body = fnBody("startTracking");
    expect(body).toContain("showNotification(");
    expect(body).toContain("updateTray();");
  });

  it("there is no other way to start capture", () => {
    // Server-driven starts (an open session reported by /tracking/ping or the
    // status poll) call startTracking(), so they get the same notification.
    expect(MAIN.match(/isTracking = true/g)).toHaveLength(1);
  });

  it("the tray shows what is recorded, and stopping updates it", () => {
    // Wording per state is checked in captureIndicator.test.js (3.4).
    expect(fnBody("updateTray")).toContain("Recording: ${recordingNow()}");
    expect(fnBody("stopTracking")).toContain("updateTray();");
  });
});
