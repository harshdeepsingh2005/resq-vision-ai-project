"""Versioned CV inference wrapper producing typed predictions, maturity state, and overlays."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image

from ml.src.datasets.flood_dataset import DEFAULT_MEAN, DEFAULT_STD, load_image_tensor
from ml.src.models.unet import UNet

MODEL_NAME = "unet_flood_baseline"
MODEL_VERSION = "0.1.0"


class FloodSegmentationPredictor:
    """Runs local PyTorch U-Net inference and saves translucent flood-mask overlays."""

    def __init__(
        self,
        checkpoint_path: Path | None = None,
        image_size: int = 256,
        flood_threshold: float = 0.5,
        modality: str = "rgb",
    ) -> None:
        self.image_size = image_size
        self.flood_threshold = flood_threshold
        self.modality = modality
        self.device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
        self.model = UNet(in_channels=3, num_classes=2, base_channels=32).to(self.device)
        self.weights_loaded = False
        self.weights_digest = "untrained_baseline_init"
        self.dataset_provenance = "none (untrained initialization)"
        self.maturity_state = "untrained"

        if checkpoint_path is not None and checkpoint_path.exists():
            payload = torch.load(checkpoint_path, map_location=self.device)
            self.model.load_state_dict(payload["model_state_dict"])
            self.weights_loaded = True
            self.weights_digest = hashlib.sha256(checkpoint_path.read_bytes()).hexdigest()[:16]
            self.dataset_provenance = payload.get("dataset_provenance", "local_manifest")
            self.maturity_state = "evaluated" if payload.get("val_metrics") else "trained"

        self.model.eval()

    def predict(
        self,
        image_path: Path,
        overlay_path: Path,
        analysis_id: str,
        incident_id: str,
        media_id: str,
        transparent_only: bool = False,
    ) -> dict[str, Any]:
        """Run segmentation on an image file, write overlay PNG, and return typed contract."""
        t0 = time.perf_counter()
        is_tiff = image_path.suffix.lower() in {".tif", ".tiff"}
        if is_tiff:
            import tifffile

            arr = tifffile.imread(str(image_path))
            if arr.ndim == 3 and arr.shape[2] <= 16 and arr.shape[0] > 16:
                arr = np.transpose(arr, (2, 0, 1))
            orig_h, orig_w = (arr.shape[1], arr.shape[2]) if arr.ndim == 3 else (arr.shape[0], arr.shape[1])
            base_rgba = None
            bands = arr.shape[0] if arr.ndim == 3 else 1
        else:
            with Image.open(image_path) as img:
                orig_w, orig_h = img.size
                base_rgba = img.convert("RGBA") if not transparent_only else None
            arr = None
            bands = 3

        # Multispectral Sentinel-2 GeoTIFF (>=4 bands): use physical NDWI water mask instead of SAR-only U-Net
        if is_tiff and arr is not None and bands >= 4:
            green = arr[1].astype(np.float32)
            nir = arr[7].astype(np.float32) if bands >= 8 else arr[3].astype(np.float32)
            denom = green + nir
            ndwi = np.where(np.abs(denom) > 1e-6, (green - nir) / denom, 0.0)
            valid_mask = np.isfinite(green) & np.isfinite(nir) & (denom > 0)
            flood_mask = valid_mask & (ndwi > 0.05)
            prob_arr = np.clip((ndwi + 0.2) / 0.8, 0.0, 1.0)
            flood_fraction = float(np.mean(flood_mask))
            mean_flood_score = float(np.mean(prob_arr[flood_mask])) if np.any(flood_mask) else 0.0
        else:
            modality = "sar_dual_pol" if is_tiff else self.modality
            tensor = load_image_tensor(image_path, image_size=self.image_size, modality=modality).unsqueeze(0).to(self.device)

            with torch.no_grad():
                logits = self.model(tensor)
                probs = torch.softmax(logits, dim=1)[0]
                flood_prob = probs[1].cpu().numpy()

            prob_img = Image.fromarray((flood_prob * 255.0).astype(np.uint8), mode="L").resize(
                (orig_w, orig_h), Image.Resampling.BILINEAR
            )
            prob_arr = np.asarray(prob_img, dtype=np.float32) / 255.0
            flood_mask = prob_arr >= self.flood_threshold
            if is_tiff and arr is not None:
                band0 = arr[0] if (arr.ndim == 3 and arr.shape[0] <= 16) else arr
                valid_mask = np.isfinite(band0) & (band0 > -100.0)
                flood_mask = flood_mask & valid_mask
            flood_fraction = float(np.mean(flood_mask))
            mean_flood_score = float(np.mean(prob_arr[flood_mask])) if np.any(flood_mask) else 0.0

        # Electric Cyan (#06B6D4) translucent flood-water mask overlay (alpha=0 outside flood on GeoTIFFs)
        overlay_rgba = np.zeros((orig_h, orig_w, 4), dtype=np.uint8)
        overlay_rgba[flood_mask] = [6, 182, 212, 185]
        overlay_layer = Image.fromarray(overlay_rgba, mode="RGBA")
        overlay_img = (
            Image.alpha_composite(base_rgba, overlay_layer)
            if (base_rgba is not None and not transparent_only)
            else overlay_layer
        )
        overlay_path.parent.mkdir(parents=True, exist_ok=True)
        overlay_img.save(overlay_path, format="PNG")
        duration_ms = int((time.perf_counter() - t0) * 1000)

        quality_flags = ["needs_human_review"]
        if not self.weights_loaded:
            quality_flags.append("untrained_baseline_weights")
        if 0.0 < mean_flood_score < 0.65:
            quality_flags.append("low_confidence_score")

        limitations = [
            "Model scores are uncalibrated softmax outputs, not calibrated probabilities.",
            "Flood-extent segmentation does not estimate water depth, velocity, structural damage, or casualties.",
        ]
        if not self.weights_loaded:
            limitations.append(
                "UNTRAINED MODEL: No trained checkpoint found on disk; output is random initialization, not disaster intelligence."
            )

        return {
            "analysis_id": analysis_id,
            "incident_id": incident_id,
            "task": "semantic_segmentation",
            "model": {
                "name": MODEL_NAME,
                "version": MODEL_VERSION,
                "weights_digest": self.weights_digest,
                "weights_loaded": self.weights_loaded,
                "maturity_state": self.maturity_state,
                "dataset_provenance": self.dataset_provenance,
            },
            "preprocessing": {
                "image_size": self.image_size,
                "modality": self.modality,
                "mean": list(DEFAULT_MEAN),
                "std": list(DEFAULT_STD),
            },
            "runtime": {
                "device": str(self.device),
                "duration_ms": duration_ms,
            },
            "input": {
                "media_id": media_id,
                "width": orig_w,
                "height": orig_h,
            },
            "predictions": {
                "classes": [
                    {
                        "label": "flood_water",
                        "pixel_fraction": round(flood_fraction, 4),
                        "mean_score": round(mean_flood_score, 4),
                        "confidence_summary": "uncalibrated_model_score",
                    },
                    {
                        "label": "background",
                        "pixel_fraction": round(1.0 - flood_fraction, 4),
                        "mean_score": round(float(np.mean(1.0 - prob_arr[~flood_mask])) if np.any(~flood_mask) else 0.0, 4),
                        "confidence_summary": "uncalibrated_model_score",
                    },
                ],
                "overlay_uri": str(overlay_path),
            },
            "quality_flags": quality_flags,
            "limitations": limitations,
        }
