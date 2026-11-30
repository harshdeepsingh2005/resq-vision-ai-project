# Dataset Card — Selected Datasets

| Priority | Dataset | Modality | Size / Scale | Classes | Source | Status |
|---|---|---|---|---|---|---|
| 1 (Must download) | **Sen1Floods11** (`v1.1`) | Satellite (`sar_dual_pol` / Sentinel-1 & 2) | ~1.7 GB benchmark | 2 (`background`, `flood_water`) | https://github.com/cloudtostreet/Sen1Floods11 | `not_downloaded` |
| 2 (Second priority) | **FloodNet** (`v1.0`) | Drone RGB | 2,343 images | 10 semantic classes (flooded buildings, roads, water, etc.) | https://github.com/BinaLab/FloodNet-Supervised_v1.0 | `not_downloaded` |
| 3 (Optional expansion) | **Landslide4Sense** (`v1.0`) | Multispectral + SAR/DEM | ~3.1 GB compressed | 2 (`background`, `landslide`) | https://zenodo.org/records/10463239 | `not_downloaded` |

All splits must be event-aware (`validate_manifest` enforces zero `event_id` overlap across `train`/`val`/`test`).
