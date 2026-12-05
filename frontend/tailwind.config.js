/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,jsx,ts,tsx}",
  ],
  theme: {
    extend: {
      // Temveris type: Instrument Sans (loaded non-blocking in index.html),
      // falling back to the system UI font offline.
      fontFamily: {
        sans: ['"Instrument Sans"', "ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "Roboto", "Helvetica Neue", "Arial", "sans-serif"],
      },
      colors: {
        // Temveris brand palette (logo-aligned)
        // Logo dark blue: #4F46B8   |   Logo green: #2A9D6F
        "brand-blue":        "#4F46B8",
        "brand-blue-dark":   "#3B3494",
        "brand-blue-light":  "#EEEDFB",
        "brand-blue-mid":    "#C3BFF0",
        "brand-green":       "#2A9D6F",
        "brand-green-dark":  "#1F7A55",
        "brand-green-light": "#E5F4EE",
        "brand-green-mid":   "#A6D9C3",
        // Primary call-to-action teal. The same #4F46B8 the Log in button uses
        // inline (pages/Login.jsx), named here so the activation flow references
        // the colour rather than repeating the hex a third time.
        "brand-teal":        "#4F46B8",
        "brand-teal-dark":   "#3B3494",
        // Page ground for the activation flow: a near-white with a hint of the
        // brand green, so the white cards read as raised without a heavy shadow.
        "brand-canvas":      "#F5F8F8",
      },
      boxShadow: {
        brand:      "0 4px 14px rgba(79,70,184,0.30)",
        brandSoft:  "0 2px 8px rgba(79,70,184,0.20)",
        brandGreen: "0 4px 14px rgba(42,157,111,0.30)",
      },
      backgroundImage: {
        "brand-gradient":      "linear-gradient(135deg,#4F46B8 0%,#3B3494 100%)",
        "brand-gradient-soft": "linear-gradient(135deg,#EEEDFB 0%,#E5F4EE 100%)",
      },
    },
  },
  plugins: [],
};
