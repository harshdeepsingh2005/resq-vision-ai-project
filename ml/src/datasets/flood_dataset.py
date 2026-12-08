"""Shared preprocessing, 2-band SAR GeoTIFF handling, and leakage-checked dataset loading."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import tifffile
import torch
import torch.nn.functional as F
from PIL import Image
from torch.utils.data import Dataset

DEFAULT_MEAN = (0.485, 0.456, 0.406)
DEFAULT_STD = (0.229, 0.224, 0.225)
IGNORE_INDEX = 255


@dataclass(frozen=True)
class ManifestSample:
    """Single image-mask pair with event/region metadata to guard against split leakage."""

    image_path: Path
    mask_path: Path
    event_id: str
    split: str
    modality: str = "rgb"


def _normalize_sar_array(arr: np.ndarray, image_size: int) -> torch.Tensor:
    """Convert (2, H, W) or (H, W, 2) float32 SAR dB bands [VV, VH] to (3, S, S) tensor."""
    if arr.ndim == 2:
        arr = np.stack([arr, arr], axis=0)
    elif arr.ndim == 3 and arr.shape[0] not in (2, 3) and arr.shape[2] in (2, 3):
        arr = np.transpose(arr, (2, 0, 1))

    vv = np.nan_to_num(arr[0].astype(np.float32), nan=-35.0, posinf=5.0, neginf=-35.0)
    vh = np.nan_to_num(arr[1].astype(np.float32) if arr.shape[0] > 1 else vv, nan=-35.0, posinf=5.0, neginf=-35.0)

    vv_norm = np.clip((vv + 35.0) / 40.0, 0.0, 1.0)
    vh_norm = np.clip((vh + 35.0) / 40.0, 0.0, 1.0)
    diff_norm = np.clip((vv_norm - vh_norm + 1.0) * 0.5, 0.0, 1.0)

    stacked = np.stack([vv_norm, vh_norm, diff_norm], axis=0)  # (3, H, W)
    t = torch.from_numpy(stacked).unsqueeze(0)
    resized = F.interpolate(t, size=(image_size, image_size), mode="bilinear", align_corners=False)
    return resized.squeeze(0)


def preprocess_image(
    image: Image.Image,
    image_size: int = 256,
    modality: str = "rgb",
    mean: tuple[float, float, float] = DEFAULT_MEAN,
    std: tuple[float, float, float] = DEFAULT_STD,
) -> torch.Tensor:
    """Resize and normalise PIL imagery deterministically; handles RGB or single-band SAR."""
    if modality == "sar_dual_pol":
        arr = np.asarray(image, dtype=np.float32)
        return _normalize_sar_array(arr, image_size=image_size)

    rgb = image.convert("RGB").resize((image_size, image_size), Image.Resampling.BILINEAR)
    arr = np.asarray(rgb, dtype=np.float32) / 255.0
    mean_arr = np.asarray(mean, dtype=np.float32)
    std_arr = np.asarray(std, dtype=np.float32)
    arr = (arr - mean_arr) / std_arr
    return torch.from_numpy(np.transpose(arr, (2, 0, 1)).copy())


def load_image_tensor(path: Path, image_size: int = 256, modality: str = "rgb") -> torch.Tensor:
    """Load an image file (using tifffile for multi-band SAR GeoTIFFs)."""
    if modality == "sar_dual_pol" and path.suffix.lower() in {".tif", ".tiff"}:
        arr = tifffile.imread(str(path))
        return _normalize_sar_array(arr, image_size=image_size)
    with Image.open(path) as img:
        return preprocess_image(img, image_size=image_size, modality=modality)


def load_mask_tensor(path: Path, image_size: int = 256) -> torch.Tensor:
    """Load label mask preserving -1/NoData as IGNORE_INDEX (255), 0 as background, >0 as flood."""
    if path.suffix.lower() in {".tif", ".tiff"}:
        arr = tifffile.imread(str(path)).astype(np.int64)
    else:
        with Image.open(path) as msk:
            arr = np.asarray(msk.convert("L"), dtype=np.int64)

    mapped = np.where(arr < 0, IGNORE_INDEX, np.where(arr > 0, 1, 0)).astype(np.int64)
    t = torch.from_numpy(mapped).unsqueeze(0).unsqueeze(0).float()
    resized = F.interpolate(t, size=(image_size, image_size), mode="nearest")
    return resized.squeeze(0).squeeze(0).long()


def load_manifest(manifest_path: Path, split: str | None = None) -> list[ManifestSample]:
    """Load dataset manifest CSV (columns: image_path, mask_path, event_id, split, modality)."""
    samples: list[ManifestSample] = []
    base = manifest_path.parent
    with manifest_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            row_split = row["split"].strip()
            if split is not None and row_split != split:
                continue
            samples.append(
                ManifestSample(
                    image_path=(base / row["image_path"].strip()).resolve(),
                    mask_path=(base / row["mask_path"].strip()).resolve(),
                    event_id=row.get("event_id", "unknown").strip(),
                    split=row_split,
                    modality=row.get("modality", "rgb").strip() or "rgb",
                )
            )
    return samples


def _read_hw(path: Path) -> tuple[int, int]:
    if path.suffix.lower() in {".tif", ".tiff"}:
        with tifffile.TiffFile(str(path)) as tif:
            shape = tif.pages[0].shape
            return (shape[1], shape[2]) if len(shape) == 3 else (shape[0], shape[1])
    with Image.open(path) as img:
        w, h = img.size
        return (h, w)


def validate_manifest(manifest_path: Path) -> dict[str, Any]:
    """Validate CSV schema, file existence, image/mask dimensions, and event-split leakage."""
    errors: list[str] = []
    if not manifest_path.exists():
        return {"valid": False, "total_samples": 0, "split_counts": {}, "event_leakage_detected": False, "errors": ["Manifest file not found."]}

    with manifest_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        required_cols = {"image_path", "mask_path", "event_id", "split"}
        if not reader.fieldnames or not required_cols.issubset(set(reader.fieldnames)):
            return {
                "valid": False,
                "total_samples": 0,
                "split_counts": {},
                "event_leakage_detected": False,
                "errors": [f"Malformed manifest header; required columns: {sorted(required_cols)}"],
            }

    samples = load_manifest(manifest_path)
    split_events: dict[str, set[str]] = {"train": set(), "val": set(), "test": set()}
    split_counts: dict[str, int] = {"train": 0, "val": 0, "test": 0}

    for idx, sample in enumerate(samples):
        if sample.split not in split_events:
            errors.append(f"Row {idx}: invalid split '{sample.split}'")
            continue
        split_counts[sample.split] += 1
        split_events[sample.split].add(sample.event_id)

        if not sample.image_path.exists():
            errors.append(f"Row {idx}: missing image {sample.image_path}")
            continue
        if not sample.mask_path.exists():
            errors.append(f"Row {idx}: missing mask {sample.mask_path}")
            continue

        try:
            img_hw = _read_hw(sample.image_path)
            msk_hw = _read_hw(sample.mask_path)
            if img_hw != msk_hw:
                errors.append(f"Row {idx}: image dimensions {img_hw} != mask dimensions {msk_hw}")
        except Exception as exc:
            errors.append(f"Row {idx}: unreadable raster ({exc})")

    leakage = (
        (split_events["train"] & split_events["val"])
        | (split_events["train"] & split_events["test"])
        | (split_events["val"] & split_events["test"])
    )
    if leakage:
        errors.append(f"Event leakage detected across splits: {sorted(leakage)}")

    return {
        "valid": len(errors) == 0 and len(samples) > 0,
        "total_samples": len(samples),
        "split_counts": split_counts,
        "event_leakage_detected": len(leakage) > 0,
        "errors": errors,
    }


class FloodSegmentationDataset(Dataset):
    """PyTorch Dataset backed by an event-split manifest CSV."""

    def __init__(
        self,
        samples: Iterable[ManifestSample],
        image_size: int = 256,
        augment: bool = False,
    ) -> None:
        self.samples = list(samples)
        self.image_size = image_size
        self.augment = augment
        self._cache: dict[int, tuple[torch.Tensor, torch.Tensor]] = {}

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor]:
        cached = self._cache.get(idx)
        if cached is None:
            sample = self.samples[idx]
            image_t = load_image_tensor(sample.image_path, image_size=self.image_size, modality=sample.modality)
            mask_t = load_mask_tensor(sample.mask_path, image_size=self.image_size)
            cached = (image_t, mask_t)
            self._cache[idx] = cached
        image_t, mask_t = cached[0].clone(), cached[1].clone()

        if self.augment and torch.rand(1).item() > 0.5:
            image_t = torch.flip(image_t, dims=[2])
            mask_t = torch.flip(mask_t, dims=[1])

        return image_t, mask_t
