import { BRAND } from "../../brand";

/**
 * Brand panel on the left of the auth shell (desktop widths only — the layout
 * hides it below `lg`, where the form card stands alone).
 *
 * No artwork with baked-in text: a gradient in the brand colour with the
 * wordmark and tagline rendered from src/brand.js, so a rebrand needs no new
 * picture here.
 */
export default function AuthHeroPanel() {
  return (
    <div
      className="relative w-full min-h-screen flex flex-col justify-center px-12 py-16 overflow-hidden"
      style={{
        background: `radial-gradient(circle at 20% 15%, rgba(255,255,255,0.14), transparent 45%),
                     linear-gradient(160deg, ${BRAND.primaryColor} 0%, #0B2233 100%)`,
      }}
    >
      <img
        src={BRAND.wordmarkWhite}
        alt=""
        aria-hidden="true"
        className="h-12 w-auto self-start select-none"
        draggable={false}
      />
      <p className="mt-8 max-w-md text-4xl font-bold leading-tight text-white">
        {BRAND.tagline}
      </p>
    </div>
  );
}
