// Playback markers (R30; AT15 "chronological stills with accurate missing/
// deleted states"): where one worker's day has no screenshot, say so instead
// of letting the grid close up.
import { parseUTC } from "../../lib/orgTime";

const MIN_GAP_MS = 2 * 60 * 1000;

/**
 * `visible` are the stills on screen, `all` every still of the day (the idle
 * filter must not invent gaps), `deleted` the deleted frames ({timestamp}).
 * Returns entries in display order: {kind: "shot", s} | {kind: "deleted", d} |
 * {kind: "gap", start, end} (ms).
 *
 * ponytail: a gap is more than twice the day's median spacing, so it needs
 * three captures to judge; pass the configured interval if that falls short.
 */
export function playbackEntries(visible, all, deleted, newestFirst) {
  const t = (v) => parseUTC(v).getTime();
  const entries = visible.map((s) => ({ kind: "shot", at: t(s.timestamp), s }));
  deleted.forEach((d) => entries.push({ kind: "deleted", at: t(d.timestamp), d }));

  // A deleted frame was still captured: it is not a gap.
  const times = [...all, ...deleted].map((x) => t(x.timestamp)).sort((a, b) => a - b);
  const gaps = times.slice(1).map((v, i) => v - times[i]);
  if (gaps.length >= 2) {
    const median = [...gaps].sort((a, b) => a - b)[Math.floor(gaps.length / 2)];
    const limit = Math.max(2 * median, MIN_GAP_MS);
    gaps.forEach((g, i) => {
      if (g > limit) entries.push({ kind: "gap", at: times[i] + g / 2, start: times[i], end: times[i + 1] });
    });
  }
  return entries.sort((a, b) => (newestFirst ? b.at - a.at : a.at - b.at));
}

/** Previous/next calendar day of a "YYYY-MM-DD" key, without any timezone. */
export const shiftDay = (key, days) => {
  const [y, m, d] = key.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d + days)).toISOString().slice(0, 10);
};
