"""Sensor-independent satellite provider abstraction for offline & local ingestion."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ProviderCapability:
    provider_id: str
    platform: str
    sensor: str
    supported_presets: tuple[str, ...]
    licence: str
    offline_ready: bool
    notes: str


class SatelliteProvider(ABC):
    """Base adapter contract: SatelliteProvider -> SceneDiscovery -> Ingestion -> RasterProduct."""

    @abstractmethod
    def capability(self) -> ProviderCapability:
        ...

    @abstractmethod
    def validate_asset(self, path: Path) -> dict[str, Any]:
        ...


class Sentinel1Provider(SatelliteProvider):
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_id="sentinel1",
            platform="Sentinel-1",
            sensor="C-SAR",
            supported_presets=("s1_vv", "s1_vh", "s1_pol_diff", "s1_water_thresh"),
            licence="Copernicus Open Access / CC BY 4.0",
            offline_ready=True,
            notes="Primary flood-observation source; requires speckle/terrain/permanent-water caveats.",
        )

    def validate_asset(self, path: Path) -> dict[str, Any]:
        return {"exists": path.exists(), "format": path.suffix.lower(), "sensor": "C-SAR"}


class Sentinel2Provider(SatelliteProvider):
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_id="sentinel2",
            platform="Sentinel-2",
            sensor="MSI",
            supported_presets=("s2_true_colour", "s2_false_colour", "ndwi", "mndwi", "cloud_mask"),
            licence="Copernicus Open Access",
            offline_ready=False,
            notes="Optical multispectral; algorithms implemented, awaiting local S2 scene import.",
        )

    def validate_asset(self, path: Path) -> dict[str, Any]:
        return {"exists": path.exists(), "format": path.suffix.lower(), "sensor": "MSI"}


class LandsatProvider(SatelliteProvider):
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_id="landsat",
            platform="Landsat 8/9",
            sensor="OLI/TIRS",
            supported_presets=("l8_true_colour", "l8_false_colour", "ndwi", "mndwi"),
            licence="USGS Public Domain",
            offline_ready=False,
            notes="Historical Collection 2 adapter; awaiting local Landsat GeoTIFF import.",
        )

    def validate_asset(self, path: Path) -> dict[str, Any]:
        return {"exists": path.exists(), "format": path.suffix.lower(), "sensor": "OLI"}


class CopernicusDEMProvider(SatelliteProvider):
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_id="copernicus_dem",
            platform="Copernicus DEM",
            sensor="GLO-30",
            supported_presets=("dem_elevation", "dem_slope", "dem_hillshade"),
            licence="Copernicus DEM Licence",
            offline_ready=False,
            notes="Slope/hillshade algorithms verified; awaiting local DEM GeoTIFF import.",
        )

    def validate_asset(self, path: Path) -> dict[str, Any]:
        return {"exists": path.exists(), "format": path.suffix.lower(), "sensor": "DEM"}


class GPMIMERGProvider(SatelliteProvider):
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_id="gpm_imerg",
            platform="NASA GPM",
            sensor="IMERG",
            supported_presets=("gpm_rate", "gpm_accumulation"),
            licence="NASA Earthdata Open",
            offline_ready=False,
            notes="Contextual satellite precipitation estimates only; not ground-gauge flood depth.",
        )

    def validate_asset(self, path: Path) -> dict[str, Any]:
        return {"exists": path.exists(), "format": path.suffix.lower(), "sensor": "IMERG"}


class NASAFIRMSProvider(SatelliteProvider):
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_id="nasa_firms",
            platform="VIIRS / MODIS",
            sensor="FIRMS",
            supported_presets=("firms_active_fire_points",),
            licence="NASA LANCE Open",
            offline_ready=False,
            notes="Optional future fire-detection module; point detections, not verified fire perimeters.",
        )

    def validate_asset(self, path: Path) -> dict[str, Any]:
        return {"exists": path.exists(), "format": path.suffix.lower(), "sensor": "VIIRS"}


PROVIDER_REGISTRY: dict[str, SatelliteProvider] = {
    "sentinel1": Sentinel1Provider(),
    "sentinel2": Sentinel2Provider(),
    "landsat": LandsatProvider(),
    "copernicus_dem": CopernicusDEMProvider(),
    "gpm_imerg": GPMIMERGProvider(),
    "nasa_firms": NASAFIRMSProvider(),
}

