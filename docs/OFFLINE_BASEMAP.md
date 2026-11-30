# Offline Basemap Documentation

## Source & Licence
- **Dataset:** Natural Earth 1:110m Physical & Cultural Vector Data (`ne_110m_land`, `ne_110m_lakes`, `ne_110m_rivers_lake_centerlines`, `ne_110m_admin_0_countries`).
- **Licence:** Public Domain (Natural Earth Terms of Use).
- **Storage Footprint:** ~1.02 MB total in `frontend/public/geo/`.
- **Coverage & Resolution:** Global at 1:110,000,000 scale (`EPSG:4326`). Suitable for continental/regional situational awareness and AOI framing; **not** street-level or local road-network resolution.
- **Offline Guarantee:** Served directly as static assets from Vite / local build (`dist/geo/`); zero external tile server requests at runtime.

