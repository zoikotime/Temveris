/**
 * Task 3.1 (R7; handoff F14-F16 "Default OFF"): screenshots and input
 * measurement start OFF, return to OFF on logout, and are independent: input
 * can be sent without an image, and with input off no input-derived value
 * (counts, OS active/idle seconds) leaves the machine.
 *
 * main.js cannot be imported outside Electron, so these tests pin its SOURCE.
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

describe("default OFF", () => {
  it("starts with screenshots and input measurement off", () => {
    expect(MAIN).toMatch(/^let screenshotEnabled = false;/m);
    expect(MAIN).toMatch(/^let trackMouse = false;/m);
    expect(MAIN).toMatch(/^let trackKeyboard = false;/m);
  });

  it("returns to off when the session policy is dropped", () => {
    const body = fnBody("resetResolvedPolicy");
    for (const flag of ["screenshotEnabled", "trackMouse", "trackKeyboard"]) {
      expect(body).toContain(`${flag} = false;`);
      expect(body).not.toContain(`${flag} = true;`);
    }
  });
});

describe("capture and input are separate", () => {
  const body = fnBody("captureAndUpload");

  it("sends nothing when both are off", () => {
    expect(body).toMatch(/if \(!screenshotEnabled && !inputOn\) \{[^}]*return;/);
  });

  it("takes a picture only when screenshots are on", () => {
    expect(body.indexOf("if (screenshotEnabled) {")).toBeGreaterThan(-1);
    expect(body.indexOf("if (screenshotEnabled) {"))
      .toBeLessThan(body.indexOf("captureScreenshotPng()"));
  });

  it("sends OS active and idle seconds only when input measurement is on", () => {
    expect(body).toContain("const as = inputOn ? activeSeconds : 0;");
    expect(body).toContain("if (inputOn) idleSecs = powerMonitor.getSystemIdleTime();");
  });
});

describe("fail closed (3.3)", () => {
  it("turns screenshots and input off when settings cannot be read", () => {
    const off = fnBody("captureOffUntilSettings");
    for (const flag of ["screenshotEnabled", "trackMouse", "trackKeyboard"]) {
      expect(off).toContain(`${flag} = false;`);
    }
    const fetchBody = fnBody("fetchAndApplySettings");
    // Both failure paths (HTTP error and network/parse error) go through it.
    expect(fetchBody.match(/captureOffUntilSettings\(/g)).toHaveLength(2);
  });

  it("treats a missing setting as off, not as keep-what-we-had", () => {
    const body = fnBody("fetchAndApplySettings");
    expect(body).toContain("const enabled = on(s?.screenshot_enabled);");
    expect(body).toContain("trackMouse = on(s?.track_mouse);");
    expect(body).toContain("trackKeyboard = on(s?.track_keyboard);");
  });
});
