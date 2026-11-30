# Dataset Card — Selected Datasets

| Priority | Dataset | Modality | Size / Scale | Classes | Source | Status |
|---|---|---|---|---|---|---|
| 1 (Must download) | **Sen1Floods11** (`v1.1`) | Satellite (`sar_dual_pol` Sentinel-1) | 446 HandLabeled chips (~698 MB) | 2 (`background`, `flood_water`) + `-1` NoData | https://github.com/cloudtostreet/Sen1Floods11 | `ready` |
| 2 (Second priority) | **FloodNet** (`v1.0`) | Drone RGB | 2,343 images | 10 semantic classes (flooded buildings, roads, water, etc.) | https://github.com/BinaLab/FloodNet-Supervised_v1.0 | `not_downloaded` |
| 3 (Optional expansion) | **Landslide4Sense** (`v1.0`) | Multispectral + SAR/DEM | ~3.1 GB compressed | 2 (`background`, `landslide`) | https://zenodo.org/records/10463239 | `not_downloaded` |

Note on `Sen1Floods11`: The official `flood_train_data.csv`, `flood_valid_data.csv`, and `flood_test_data.csv` split chips across 10 countries, while `flood_bolivia_data.csv` (15 chips) is a geographically held-out event in the test split.
