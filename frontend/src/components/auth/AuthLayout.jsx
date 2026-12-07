import { BRAND } from "../../brand";

const logo = BRAND.wordmark;

/**
 * Auth screens: a quiet ledger-ruled page with one record card. The card is
 * white with a thin rule border and a single brand-coloured top edge, like an
 * index card in a register. No animated blobs or gradient frames.
 */
export default function AuthLayout({
  children,
  footer,
  maxWidth = "max-w-[400px]",
  showLogo = true,
  aside = null,
}) {
  const card = (
    <div
      className="relative min-h-screen w-full flex items-center justify-center px-4 py-10"
      style={{
        backgroundColor: "#F5F6FA",
        // Faint ledger rules: the page reads as paper from a time register.
        backgroundImage:
          "repeating-linear-gradient(180deg, transparent 0 31px, rgba(30,27,58,0.045) 31px 32px)",
      }}
    >
      <div className={`w-full ${maxWidth} page-enter-active`}>
        <div
          className="rounded-2xl bg-white border border-[#DCDFEA] shadow-[0_18px_40px_-24px_rgba(30,27,58,0.35)] overflow-hidden"
        >
          <div aria-hidden className="h-1 w-full" style={{ background: BRAND.primaryColor }} />
          <div className="px-6 sm:px-8 py-7 sm:py-8">
            {showLogo && (
              <div className="flex justify-start mb-6">
                <img
                  src={logo}
                  alt={BRAND.name}
                  className="h-12 sm:h-14 w-auto select-none"
                  draggable={false}
                />
              </div>
            )}
            {children}
          </div>
        </div>

        {footer && (
          <div className="mt-5 text-center text-xs text-slate-500">
            {footer}
          </div>
        )}
      </div>
    </div>
  );

  // Optional brand panel on the left at desktop widths. Below `lg` it is not
  // rendered and the card stands alone.
  if (!aside) return card;
  return (
    <div className="flex min-h-screen w-full items-stretch">
      <aside className="hidden lg:block lg:w-[48%] xl:w-[46%] shrink-0">
        {aside}
      </aside>
      <div className="flex-1 min-w-0">
        <div className="lg:sticky lg:top-0">{card}</div>
      </div>
    </div>
  );
}
