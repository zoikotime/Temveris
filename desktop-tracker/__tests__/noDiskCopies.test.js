/**
 * Task 3.7 (AT18 "retention removes ... queued copies"): the agent keeps no
 * copy of a screenshot on disk. It writes only its session, saved credentials
 * and preferences, so a capture that fails to upload is dropped, never queued.
 */
import { describe, it, expect } from "vitest";
import fs from "fs";
import path from "path";

const SOURCES = fs.readdirSync(path.resolve(__dirname, ".."))
  .filter((f) => f.endsWith(".js"))
  .map((f) => [f, fs.readFileSync(path.resolve(__dirname, "..", f), "utf-8")]);

describe("no screenshot copies on disk", () => {
  it("every file write targets the session, credentials or preferences file", () => {
    const targets = [];
    for (const [, src] of SOURCES) {
      for (const m of src.matchAll(/fs\.(?:promises\.)?(writeFile\w*|appendFile\w*|createWriteStream|copyFile\w*|rename\w*)\(\s*([A-Z_]+|[^,)]+)/g)) {
        targets.push(m[2].trim());
      }
    }
    expect(targets.sort()).toEqual(["CREDS_FILE", "PREFS_FILE", "SESSION_FILE"]);
  });
});
