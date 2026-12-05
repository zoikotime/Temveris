// The one place the web app takes its product identity from. To rebrand,
// change these values and replace the image files (brand/build_assets.py
// regenerates them from brand/). The backend's equivalent is
// backend/app/brand.py; index.html carries the same name for the first paint.
import wordmark from "./assets/Temveris_Logo_PNG.png";
import wordmarkSvg from "./assets/Temveris_Logo.svg";
import wordmarkWhite from "./assets/Temveris_Logo_White.svg";
import icon from "./assets/Temveris_Icon_PNG.png";

export const BRAND = Object.freeze({
  name: "Temveris",
  shortName: "Temveris",
  tagline: "The Trusted Record of Work",
  supportEmail: "support@temveris.example",
  publicOrigin: (import.meta.env.VITE_PUBLIC_ORIGIN || "https://app.temveris.example").replace(/\/+$/, ""),
  copyrightHolder: "Temveris",
  primaryColor: "#4F46B8",
  wordmark,        // PNG wordmark, light backgrounds
  wordmarkSvg,     // vector wordmark, light backgrounds
  wordmarkWhite,   // vector wordmark, dark backgrounds (sidebars)
  icon,            // square app icon
});
