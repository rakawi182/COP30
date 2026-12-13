# COP30 – GeoDataManager

A progressive web app (PWA) that reports terrain and gravity-field quantities at one point: from the
Copernicus GLO-30 digital surface model (and DEMNAS), a tesseroid terrain correction, and the
XGM2019e gravity-field functionals. It runs entirely in the browser, works offline once opened, and can
take the point from the phone's GPS.

**Live app:** <https://rakawi182.github.io/COP30/>

## What it reports

- **Terrain** from Copernicus GLO-30 (1″, DSM, EGM2008 heights) or DEMNAS (0.27″, BIG): orthometric height H,
  ellipsoidal height h = H + N with N from an EGM2008 geoid grid, slope, aspect, curvatures, height statistics.
- **Terrain correction**: spherical tesseroids, 3-point Gauss–Legendre, ρ = 2670 kg/m³, inside a chosen window.
- **XGM2019e functionals** from 17 ICGEM grids: geoid, height anomalies, gravity disturbance and anomalies,
  simple Bouguer anomaly, complete spherical Bouguer anomaly (CSB) and isostatic anomaly (ISO), and others.
- **Summary cards, coverage warnings and a "Data in use" panel** that name the model, reference frame and
  grid behind every number.
- **Map** with hillshade, slope and terrain tints, contours and rivers (RBI 1:25,000, BIG), and roads and
  trails (OpenStreetMap). Tap to set the point, a profile A–B, centre, zoom and full screen.
- **GPS**: the fix is compared with the DEM (h(GPS) − h and h(GPS) − H).
- **Comparison** of Copernicus GLO-30 and DEMNAS at the same point.
- **Accuracy and limitations** and **methods and references** sections, written from the product
  documents and papers listed in [CITATIONS.md](CITATIONS.md).
- **Self-check**: a regression test that compares the app's output at the default point with recorded values.

## Embedded data

The app contains its data, so nothing is uploaded or downloaded after the first visit:

| Data | Content |
| --- | --- |
| Copernicus GLO-30 | 857 × 853 cells, 1″, 112.50–112.74° E, 7.73–7.50° S (Arc ASCII Grid) |
| XGM2019e | 17 ICGEM grids, 0.01° step, 112–113° E, 8–7° S |
| DEMNAS | tile 1608-13, clipped to the same area |
| EGM2008 geoid | 0.01° grid for N |
| Map layers | RBI 1:25,000 (BIG) and OpenStreetMap extracts |

Outside this area the app can still use files you pick yourself (a `.asc` DEM and the XGM `.zip` or `.txt`
grids); picked files override the embedded ones.

## Install

Open the live app over HTTPS, then:

- **Android (Chrome):** menu ⋮ → *Install app*.
- **iOS (Safari):** Share → *Add to Home Screen*.
- **Desktop (Chrome or Edge):** the install icon in the address bar.

The first visit downloads about 17 MB. After that the app opens from the cache, with or without a connection.

## GPS

Browsers expose the position only on a secure origin. GitHub Pages serves the app over HTTPS, and
`http://localhost` also counts as secure, so the **Use GPS** button works in both places and fails on a plain
`http://` address or a `file://` copy.

- Allow location access when the browser asks. If it was refused, re-enable it in the site settings.
- The app asks for high accuracy and keeps the best fix; stop it with the same button.
- GPS altitude is not the same quantity as the DEM height. The app shows the differences against both the
  ellipsoidal height h and the orthometric height H, so you can see which one your device reports.
- iOS may ask for permission each time the app is opened.

## Updates

`sw.js` serves the app from the cache and checks GitHub in the background. When a new `index.html` has been
stored, a bar offers *Reload*. Bump `VERSION` in `sw.js` only when `sw.js` itself or an icon, the manifest or
another cached asset changes; changes to `index.html` alone need no bump.

## Repository

```
index.html                 the app, with its data embedded
manifest.webmanifest       PWA manifest
sw.js                      service worker (offline and updates)
icons/                     app icons and favicon
tools/make_icons.py        regenerates icons/ (needs Pillow)
tools/embed_data.py        replaces the embedded DEM and XGM data in index.html
CITATIONS.md               references and data credits
CHANGELOG.md               release notes
```

### Run locally

```
python -m http.server 8000
```

Open <http://localhost:8000/>.

### Replace the embedded data

```
python tools/embed_data.py --html index.html --dem COP30_AOI24KM.asc --xgm XGM2019e_2159.zip --no-backup
```

Without a window and without a backup copy. Run it without arguments in a folder that holds the three files
to get a window with a RUN button. Add `--round` to round DEM heights to 0.001 m and make the file smaller.
GitHub rejects single files above 100 MB and warns above 50 MB.

### Publish

Repository *Settings → Pages → Build and deployment → Deploy from a branch → `main` / `(root)`*.
The site appears at `https://<user>.github.io/COP30/` after a minute or two.

## Data credits and licence

Data keep the terms of their providers; see [CITATIONS.md](CITATIONS.md) for credits and sources.
The repository has no `LICENSE` file yet; add one before others reuse the code.

Cite as: rakawi182 (2026). *COP30 – GeoDataManager (PWA)*. <https://github.com/rakawi182/COP30>
