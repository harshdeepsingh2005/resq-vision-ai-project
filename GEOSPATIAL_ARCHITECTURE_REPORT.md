# Geospatial Architecture Report — ResQ-Vision AI

## 1. Audit of Existing Geospatial & Map Capabilities
- **Reusable Backend (`geo_service.py`):** Existing Haversine distance, bounding-box intersection, GeoJSON polygon area approximation, and `.gpkg` SQLite inspection are clean and reusable.
- **Reusable ML Assets:** `ml/data/raw/Sen1Floods11/` contains 446 real 2-band `(2, 512, 512)` Sentinel-1 SAR GeoTIFFs (`EPSG:4326`, `ModelPixelScaleTag` + `ModelTiepointTag`), 446 hand-labeled flood masks, and `Sen1Floods11_Metadata.geojson` (12 flood events with orbit, date, and VH threshold metadata), plus our evaluated U-Net checkpoint (`ml/checkpoints/unet_flood_baseline.pt`, `0.7838` test mIoU).
- **Missing Capabilities:**
  1. Interactive GIS map engine (`MapLibre GL JS`) with offline vector/raster rendering, pan/zoom/rotate/pitch, AOI drawing, distance/area measurement, layer opacity/ordering, and feature inspection.
  2. Persistent `SatelliteScene`, `RasterProcessingJob`, `RasterProduct`, and `MapExport` database entities.
  3. Multi-satellite processing pipeline (Sentinel-1 VV/VH/change/mask, Sentinel-2 true/false-colour/NDWI/MNDWI/cloud-mask, DEM slope/hillshade, GPM IMERG rainfall accumulation, Landsat 8/9 & NASA FIRMS adapters).
  4. Map-centric Command Centre with collapsible right-hand 6-tab inspector and bottom multi-temporal timeline.

## 2. Target Architecture
- **Frontend Map Engine:** `maplibre-gl` (`>=4.7.0`) using a 100% offline local GeoJSON basemap + GeoJSON vector overlays + GeoTIFF-georeferenced PNG image sources (`image` source type in MapLibre with exact `[topLeft, topRight, bottomRight, bottomLeft]` WGS84 coordinates).
- **Backend Raster Engine:** Pure NumPy + `tifffile` + Pillow (`satellite_service.py`), extracting exact GeoTIFF affine bounds from `ModelTiepointTag` & `ModelPixelScaleTag` and serving derived raster previews and GeoJSON exports locally without GDAL/SNAP bloat or external network calls.

