"""Shared preprocessing and dataset loading for flood-extent segmentation."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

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


def preprocess_image(
    image: Image.Image,
    image_size: int = 256,
    mean: tuple[float, float, float] = DEFAULT_MEAN,
    std: tuple[float, float, float] = DEFAULT_STD,
) -> torch.Tensor:
    """Resize and normalise an RGB PIL image deterministically for train and inference."""
    rgb = image.convert("RGB").resize((image_size, image_size), Image.Resampling.BILINEAR)
    arr = np.asarray(rgb, dtype=np.float32) / 255.0
    mean_arr = np.asarray(mean, dtype=np.float32)
    std_arr = np.asarray(std, dtype=np.float32)
    arr = (arr - mean_arr) / std_arr
    # HWC -> CHW
    return torch.from_numpy(np.transpose(arr, (2, 0, 1)).copy())


def preprocess_mask(mask: Image.Image, image_size: int = 256) -> torch.Tensor:
    """Resize a binary/class segmentation mask using nearest-neighbour interpolation."""
    resized = mask.convert("L").resize((image_size, image_size), Image.Resampling.NEAREST)
    arr = np.asarray(resized, dtype=np.int64)
    # Map any positive value > 0 to class 1 (flood_water) if mask is 0/255
    binary = (arr > 0).astype(np.int64)
    return torch.from_numpy(binary)


def load_manifest(manifest_path: Path, split: str | None = None) -> list[ManifestSample]:
    """Load dataset manifest CSV (columns: image_path, mask_path, event_id, split)."""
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
                )
            )
    return samples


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
            image_t = preprocess_image(img, image_size=self.image_size)
        with Image.open(sample.mask_path) as msk:
            mask_t = preprocess_mask(msk, image_size=self.image_size)

        if self.augment and torch.rand(1).item() > 0.5:
            image_t = torch.flip(image_t, dims=[2])
            mask_t = torch.flip(mask_t, dims=[1])

        return image_t, mask_t

