# Brand masters

Every logo and icon file in the app is generated from the masters in this
folder. The current masters are the official Temveris artwork (the T mark and
the "TEMVERIS — The Trusted Record of Work" logo), cut out of the supplied
1025 px JPGs onto transparent backgrounds.

| File | What it is |
|---|---|
| `icon.png` | Square app icon, transparent corners |
| `logo.png` | Horizontal logo for light backgrounds, transparent |
| `logo-white.png` | The same logo with white lettering, for dark backgrounds |
| `icon.svg` | Optional vector icon (becomes the favicon) |
| `logo.svg` | Optional vector logo for light backgrounds |
| `logo-white.svg` | Optional vector logo for dark backgrounds |

`logo.png` and `logo-white.png` go together. A missing SVG is built from its
PNG; an SVG without its PNG is refused, so real artwork never ships next to
the placeholder.

```
backend/venv/Scripts/python brand/build_assets.py
```

It rewrites, keeping the same file names: the web app logos and favicon
(`frontend/src/assets/Temveris_*`, `frontend/public/favicon.*`, which is also
the og:image), the email header logo (`backend/app/email_assets/temveris_logo.png`),
the desktop icons (`desktop-tracker/assets/icon.{png,ico,icns}`, `icons/NxN.png`)
and the browser-extension icons. Brand colours (`frontend/tailwind.config.js`,
`BRAND` in `backend/app/email_service.py`) are changed separately. If the
logo's proportions change, update the `width`/`height` of the email `<img>`
in `backend/app/email_service.py` to half the size of
`backend/app/email_assets/temveris_logo.png`.

**Wanted from the designer:** the icon at 1024 px or larger, and the logo as
SVG or at 1600 px wide or larger. The supplied icon is 382 px, so the large
desktop icons (512 px, the macOS 1024 px icon, the 1000 px share image) are
scaled up and look slightly soft. Drop the larger files here under the same
names and rerun the script.
