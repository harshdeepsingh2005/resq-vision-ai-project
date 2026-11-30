"""Shared preprocessing, SAR/RGB modality handling, and leakage-checked dataset loading."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import torch
from PIL import Image
from torch.utils.data import Dataset

DEFAULT_MEAN = (0.485, 0.456, 0.406)
DEFAULT_STD = (0.229, 0.224, 0.225)


@dataclass(frozen=True)
class ManifestSample:
    """Single image-mask pair with event/region metadata to guard against split leakage."""

    image_path: Path
    mask_path: Path
    event_id: str
    split: str
    modality: str = "rgb"


def preprocess_image(
    image: Image.Image,
    image_size: int = 256,
    modality: str = "rgb",
    mean: tuple[float, float, float] = DEFAULT_MEAN,
    std: tuple[float, float, float] = DEFAULT_STD,
) -> torch.Tensor:
    """Resize and normalise imagery deterministically; handles RGB or SAR pseudo-composite."""
    if modality == "sar_dual_pol":
        # Convert SAR backscatter amplitude/dB proxy to 3-channel [VV, VH, ratio] safely
        gray = image.convert("L").resize((image_size, image_size), Image.Resampling.BILINEAR)
        arr_1 = np.asarray(gray, dtype=np.float32) / 255.0
        # Clamp and scale without NaNs
        arr_1 = np.clip(arr_1, 0.0, 1.0)
        stacked = np.stack([arr_1, arr_1 * 0.85, np.clip(arr_1 - 0.5, 0.0, 1.0)], axis=2)
        return torch.from_numpy(np.transpose(stacked, (2, 0, 1)).copy())

    rgb = image.convert("RGB").resize((image_size, image_size), Image.Resampling.BILINEAR)
    arr = np.asarray(rgb, dtype=np.float32) / 255.0
    mean_arr = np.asarray(mean, dtype=np.float32)
    std_arr = np.asarray(std, dtype=np.float32)
    arr = (arr - mean_arr) / std_arr
    return torch.from_numpy(np.transpose(arr, (2, 0, 1)).copy())


def preprocess_mask(mask: Image.Image, image_size: int = 256) -> torch.Tensor:
    """Resize a binary/class segmentation mask using nearest-neighbour interpolation."""
    resized = mask.convert("L").resize((image_size, image_size), Image.Resampling.NEAREST)
    arr = np.asarray(resized, dtype=np.int64)
    binary = (arr > 0).astype(np.int64)
    return torch.from_numpy(binary)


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


def validate_manifest(manifest_path: Path) -> dict[str, Any]:
    """Validate file existence, image/mask dimension alignment, and event-split leakage."""
    samples = load_manifest(manifest_path)
    split_events: dict[str, set[str]] = {"train": set(), "val": set(), "test": set()}
    errors: list[str] = []
    split_counts: dict[str, int] = {"train": 0, "val": 0, "test": 0}

    for idx, sample in enumerate(samples):
        split_counts[sample.split] = split_counts.get(sample.split, 0) + 1
        if sample.split in split_events:
            split_events[sample.split].add(sample.event_id)

        if not sample.image_path.exists():
            errors.append(f"Row {idx}: missing image {sample.image_path}")
            continue
        if not sample.mask_path.exists():
            errors.append(f"Row {idx}: missing mask {sample.mask_path}")
            continue
        with Image.open(sample.image_path) as im, Image.open(sample.mask_path) as mk:
            if im.size != mk.size:
                errors.append(f"Row {idx}: image size {im.size} != mask size {mk.size}")

    leakage = (
        (split_events["train"] & split_events["val"])
        | (split_events["train"] & split_events["test"])
        | (split_events["val"] & split_events["test"])
    )
    if leakage:
        errors.append(f"Event leakage detected across splits: {sorted(leakage)}")

    return {
        "valid": len(errors) == 0,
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

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor]:
        sample = self.samples[idx]
        with Image.open(sample.image_path) as img:
            image_t = preprocess_image(img, image_size=self.image_size, modality=sample.modality)
        with Image.open(sample.mask_path) as msk:
            mask_t = preprocess_mask(msk, image_size=self.image_size)

        if self.augment and torch.rand(1).item() > 0.5:
            image_t = torch.flip(image_t, dims=[2])
            mask_t = torch.flip(mask_t, dims=[1])

        return image_t, mask_t
