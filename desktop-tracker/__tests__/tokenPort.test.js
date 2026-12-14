/**
 * The browser hands its token to the desktop app on a port only Temveris uses.
 * 8765 is taken by another vendor's desktop app on some machines; a web
 * dashboard posting there would give that app a Temveris login.
 */
import { it, expect } from "vitest";
import fs from "fs";
import path from "path";

const MAIN = fs.readFileSync(path.resolve(__dirname, "../main.js"), "utf-8");
const DASH = fs.readFileSync(path.resolve(__dirname, "../../frontend/src/pages/Dashboard.jsx"), "utf-8");

it("the agent and the dashboard agree on the token port, and it is not 8765", () => {
  const port = Number(MAIN.match(/const TOKEN_PORT = (\d+);/)[1]);
  expect(port).not.toBe(8765);
  expect(MAIN).toMatch(/tokenServer\.listen\(TOKEN_PORT,/);
  expect(DASH).toContain(`fetch("http://127.0.0.1:${port}/set-token"`);
  expect(DASH).not.toMatch(/127\.0\.0\.1:8765/);
});
