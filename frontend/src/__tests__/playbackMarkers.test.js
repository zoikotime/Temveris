import { describe, it, expect } from "vitest";
import { playbackEntries, shiftDay } from "../components/admin/playbackMarkers";

const at = (hhmm) => ({ timestamp: `2026-12-10T${hhmm}:00Z` });
const kinds = (entries) => entries.map((e) => e.kind);

describe("playbackEntries (3.5)", () => {
  const day = ["09:00", "09:10", "09:20", "11:00", "11:10"].map(at);

  it("marks a gap well beyond the usual spacing, oldest first", () => {
    const out = playbackEntries(day, day, [], false);
    expect(kinds(out)).toEqual(["shot", "shot", "shot", "gap", "shot", "shot"]);
    const gap = out[3];
    expect(new Date(gap.start).toISOString()).toBe("2026-12-10T09:20:00.000Z");
    expect(new Date(gap.end).toISOString()).toBe("2026-12-10T11:00:00.000Z");
  });

  it("keeps the gap between the same stills newest first", () => {
    expect(kinds(playbackEntries(day, day, [], true))).toEqual(["shot", "shot", "gap", "shot", "shot", "shot"]);
  });

  it("does not turn hidden (filtered) stills into gaps", () => {
    const shown = [day[0], day[2], day[3], day[4]];
    expect(kinds(playbackEntries(shown, day, [], false))).toEqual(["shot", "shot", "gap", "shot", "shot"]);
  });

  it("shows a deleted frame in place, and it is not a gap", () => {
    const kept = day.filter((_, i) => i !== 1);
    const out = playbackEntries(kept, kept, [at("09:10")], false);
    expect(kinds(out)).toEqual(["shot", "deleted", "shot", "gap", "shot", "shot"]);
  });

  it("does not judge gaps from fewer than three captures", () => {
    const two = [at("09:00"), at("15:00")];
    expect(kinds(playbackEntries(two, two, [], false))).toEqual(["shot", "shot"]);
  });
});

describe("shiftDay", () => {
  it("crosses month and year ends", () => {
    expect(shiftDay("2026-03-01", -1)).toBe("2026-02-28");
    expect(shiftDay("2026-12-31", 1)).toBe("2027-01-01");
  });
});
