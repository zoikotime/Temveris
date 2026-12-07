import { BRAND } from "../../brand";

const INK = "#1E1B3A";
const AMBER = "#E2A33B";

// Illustrative week on the timecard. Sample figures only, not real data.
const WEEK = [
  ["Mon", "09:02", "17:31", "8h 04m"],
  ["Tue", "08:58", "17:26", "8h 03m"],
  ["Wed", "09:05", "17:40", "8h 10m"],
  ["Thu", "09:00", "17:30", "8h 00m"],
  ["Fri", "08:55", "16:10", "6h 50m"],
];

/**
 * Brand panel on the left of the auth shell (desktop widths only).
 *
 * One signature element: a drawn timecard with a week of entries and a
 * "verified" stamp, which says what the product keeps (a record of work)
 * without a photo or baked-in text. Wordmark and tagline come from
 * src/brand.js, so a rebrand needs no new artwork here.
 */
export default function AuthHeroPanel() {
  return (
    <div
      className="relative w-full min-h-screen flex flex-col justify-between px-12 xl:px-16 py-12 text-white"
      style={{ backgroundColor: INK }}
    >
      <img
        src={BRAND.wordmarkWhite}
        alt=""
        aria-hidden="true"
        className="h-14 w-auto self-start select-none"
        draggable={false}
      />

      <div className="max-w-[460px]">
        <p
          className="text-[2.6rem] xl:text-5xl font-bold leading-[1.08]"
          style={{ letterSpacing: "-0.02em" }}
        >
          {BRAND.tagline}
        </p>
        <p className="mt-4 text-base leading-relaxed text-white/70 max-w-[38ch]">
          Clock-ins, breaks, leave and approvals kept in one record that your
          team and your workers can check.
        </p>

        <figure
          aria-hidden="true"
          className="relative mt-10 rounded-xl bg-[#FBFAF6] text-[#1E1B3A] shadow-[0_24px_60px_-28px_rgba(0,0,0,0.6)] -rotate-[1.5deg]"
        >
          <div className="flex items-center justify-between px-5 pt-4 pb-3 border-b border-[#E4E1D6]">
            <span className="text-sm font-semibold">Weekly timecard</span>
            <span className="text-xs text-[#6B6880]">Demo Worker 1</span>
          </div>
          <table className="w-full text-sm tabular-nums">
            <tbody>
              {WEEK.map(([day, inT, outT, total]) => (
                <tr key={day} className="border-b border-dashed border-[#E4E1D6] last:border-0">
                  <td className="pl-5 pr-3 py-2 font-medium w-16">{day}</td>
                  <td className="px-3 py-2 text-[#6B6880] w-20">{inT}</td>
                  <td className="px-3 py-2 text-[#6B6880] w-20">{outT}</td>
                  <td className="pl-3 pr-5 py-2 text-right font-semibold">{total}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div
            className="absolute right-6 -bottom-10 rotate-[-10deg] rounded-full border-[3px] px-4 py-1.5 text-sm font-bold"
            style={{ borderColor: AMBER, color: AMBER, backgroundColor: "rgba(30,27,58,0.92)" }}
          >
            Verified
          </div>
        </figure>
      </div>

      <p className="text-xs text-white/45">
        © {new Date().getFullYear()} {BRAND.copyrightHolder}
      </p>
    </div>
  );
}
