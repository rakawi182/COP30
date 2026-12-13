# Changelog

## 1.0.0 – 2026-12-13

First release as a progressive web app.

- Installable from GitHub Pages (manifest, icons, standalone display).
- Service worker: offline use, cache-first assets, background update check for `index.html` with a reload bar.
- GPS works because the app is served over HTTPS.
- Data embedded in `index.html`: Copernicus GLO-30, XGM2019e (17 grids), DEMNAS, EGM2008 geoid grid and map layers.
- Point report with summary cards, terrain correction, XGM2019e functionals, ellipsoidal height, GLO-30 and
  DEMNAS comparison, map with profile A–B, accuracy and limitations, methods and references, and a self-check.
- `tools/embed_data.py` and `tools/make_icons.py`.
