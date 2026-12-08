# ResQ India — Data Sources, Access Constraints & Governance

**Last Audited:** 2026-12-08  
**Storage Constraint:** ~15 GiB free disk remaining on host (`MacBook Air M4`, `256 GB` SSD). Large external archives remain intentionally uncached.

---

## 1. Verified Local Data Assets (Present on Disk)

| Dataset / Asset | Local Path | Coverage & Size | Licence | Governance & Verification Notes |
|---|---|---|---|---|
| **Sen1Floods11 v1.1 (S1Hand + LabelHand)** | `ml/data/raw/Sen1Floods11/v1.1/` | `446` Sentinel-1 dual-pol (`VV, VH`) GeoTIFF chips + labels (`512x512`, `10 m`, `EPSG:4326`), incl. **68 Assam India chips** (`2016-08-12`, `[92.4014, 25.7105, 93.9652, 27.3203]`) | **CC BY 4.0** (Cloud to Street / ESA Sentinel-1) | Zero-leakage `sen1floods11_india_holdout_manifest.csv` validates (`446` samples: `277` train / `86` val / `83` test, `event_leakage_detected: false`). All `68` Assam chips are indexed by startup seeding (`max_scenes=80` with `India_*` priority). Canonical `sen1floods11_manifest.csv` retains upstream split structure (`event_leakage_detected: true` flagged honestly). |
| **India States & UTs (`ADM1`, 36 polygons)** | `ml/data/india_gis/india_states_adm1.geojson` + web copy `frontend/public/geo/india/india_states.geojson` | All 36 Indian States/UTs | **CC BY 2.5 IN** (DataMeet Community Boundaries) | Used by MapLibre/SVG map rendering & `query_india_spatial_context` (`EPSG:7755` metric projection). Survey of India disclaimer retained in metadata. |
| **India Districts (`ADM2`, 735 polygons)** | `ml/data/india_gis/india_districts_adm2.geojson` + `frontend/public/geo/india/india_districts.geojson` | 735 Indian districts (`geoBoundaries` `IND` ADM2) | **ODbL 1.0** (geoBoundaries) | Exact Shapely point/polygon district intersection & exposure screening. |
| **India River Network (54 major channels)** | `ml/data/india_gis/india_rivers.geojson` + `frontend/public/geo/india/india_rivers.geojson` | Brahmaputra, Kosi, Gandak, Ganga, Sutlej, Beas, Yamuna, etc. (`HydroRIVERS` India clip) | **Public Domain / HydroSHEDS Free Research** | Exact nearest-channel distance in km via `EPSG:7755`. |
| **India Populated Settlements (213 points)** | `ml/data/india_gis/india_settlements.geojson` + `frontend/public/geo/india/india_settlements.geojson` | 213 Indian urban/town nodes (`Natural Earth` clipped) | **Public Domain** (Natural Earth) | Carries gazetteer `pop_max` metadata only; explicit census population exposure (`population_estimate`) remains `null` (`UNKNOWN`). |
| **Natural Earth 1:110m Global Context** | `frontend/public/geo/ne_110m_*.geojson` | Global land, countries, lakes, rivers | **Public Domain** | Regional/global fallback basemap geometry. |
| **India Disaster Guidance Corpus (6 sources, 18 chunks)** | `knowledge/source_register.csv`, `knowledge/*.md`, `knowledge/india/*.md` | NDMA Flood Guidelines (`SRC-NDMA-FLOOD-2019`, `SRC-NDMA-FLOOD-CORE`), CWC Forecasting (`SRC-CWC-FORECAST-REF`), NRSC Flood Atlas (`SRC-NRSC-ATLAS-2023`), UNDRR (`SRC-UNDRR-WORDS-2020`), WMO (`SRC-WMO-FLOOD-2021`) | Public Gov / CC BY-NC-SA 3.0 IGO / WMO Open Access | Analytical methodology excerpts indexed into `KnowledgeChunk` (`pgvector` 768-dim + TF-IDF lexical retrieval). |

---

## 2. Registered External / Uncached Assets (`not_downloaded`)

The following datasets are tracked honestly in `/api/v1/datasets` and `docs/DATA_SOURCES.md` as **not locally downloaded**:
- **Sen1Floods11 `S2Hand`** (Sentinel-2 optical chips)
- **FloodNet v1.0** (aerial RGB UAV)
- **Landslide4Sense v1.0** (multispectral + DEM)
- **Copernicus DEM GLO-30**, **GPM IMERG**, **WorldPop**, **NASA FIRMS**, and live **CWC / IMD station feeds**

---

## 3. Non-Negotiable Data Governance Rules

1. **No Restricted Portal Scraping:** Never bypass login walls, CAPTCHAs, or restricted APIs on Bhuvan, NDEM, or CWC.
2. **Explicit Provenance:** Every downloaded vector layer is recorded in `ml/data/india_gis/sources_manifest.json` with source, licence, CRS (`EPSG:4326` storage / `EPSG:7755` metric distance), and clipping provenance.
3. **Zero Silent Fabrication:** Missing census population, flood depth, gauge readings, and casualty totals always resolve to `UNKNOWN` / `null`.
