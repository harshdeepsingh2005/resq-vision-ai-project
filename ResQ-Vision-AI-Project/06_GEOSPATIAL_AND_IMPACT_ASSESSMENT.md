# 06 — Geospatial and Impact Assessment

## 1. Purpose

Provide map-based context for incident evidence. Spatial functions must use explicit coordinates or verified georeferenced imagery; the system must not infer precise locations from an ordinary photograph.

## 2. Data inputs

- User-confirmed incident point or polygon.
- Georeferenced satellite/aerial raster.
- Public map features with attribution.
- User-maintained shelters, hospitals or relief points, if verified.
- User-maintained resource locations and availability, with timestamps.

## 3. Core MVP features

- Display incident location on a map.
- Display uploaded georeferenced imagery when supported.
- Display CV mask overlay when coordinate transforms are available.
- Show user-confirmed points of interest.
- Calculate straight-line distances for supported coordinates.
- Summarise area intersections only when input geometries are valid.

## 4. Stretch features

- Flood extent polygon and approximate area.
- Population exposure overlay using an appropriately licensed dataset.
- Road-network connectivity analysis.
- Alternative route candidates from a routing service.
- Multi-incident overview.

## 5. Route safety limitations

A road network or routing engine does not know whether a road is flooded, blocked, damaged or safe unless reliable current observations are integrated. The system must label computed routes as **candidate routes for human verification**, not safe routes.

## 6. Coordinate and CRS handling

- Store latitude/longitude in WGS84 where applicable.
- Record source and accuracy of coordinates.
- Preserve raster CRS and affine transform.
- Reproject geometries before area/distance calculations.
- Use suitable projected CRS for area calculations.
- Record geometry validity and processing errors.

## 7. Map layer metadata

Each layer should expose:
- layer name
- source
- source date/time
- CRS
- spatial coverage
- licence/attribution
- processing/model version
- uncertainty/limitations

## 8. Recommended libraries

- GeoPandas
- Rasterio
- Shapely
- Folium or Leaflet
- PyProj

Use a routing provider only after reviewing rate limits, attribution and data terms.
