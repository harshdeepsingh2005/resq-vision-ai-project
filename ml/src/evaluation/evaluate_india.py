"""Evaluate trained U-Net flood segmentation checkpoint specifically on Indian (Assam) Sen1Floods11 chips."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

import torch
from torch.utils.data import DataLoader

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.src.datasets.flood_dataset import FloodSegmentationDataset, load_manifest
from ml.src.evaluation.evaluate import compute_segmentation_metrics
from ml.src.models.unet import UNet


def _run_eval_subset(
    model: UNet,
    samples: list,
    device: torch.device,
    image_size: int = 256,
    batch_size: int = 8,
) -> dict[str, Any]:
    if not samples:
        return {"sample_count": 0}
    loader = DataLoader(
        FloodSegmentationDataset(samples, image_size=image_size, augment=False),
        batch_size=batch_size,
        shuffle=False,
    )
    t0 = time.perf_counter()
    all_logits, all_masks = [], []
    with torch.no_grad():
        for images, masks in loader:
            all_logits.append(model(images.to(device)).cpu())
            all_masks.append(masks)
    duration_ms = int((time.perf_counter() - t0) * 1000)
    metrics = compute_segmentation_metrics(torch.cat(all_logits, dim=0), torch.cat(all_masks, dim=0), num_classes=2)
    return {
        "sample_count": len(samples),
        "duration_ms": duration_ms,
        **metrics,
    }


def evaluate_india_assam(
    checkpoint_path: Path = Path("ml/checkpoints/unet_flood_baseline.pt"),
    holdout_manifest_path: Path = Path("ml/data/manifests/sen1floods11_india_holdout_manifest.csv"),
    canonical_manifest_path: Path = Path("ml/data/manifests/sen1floods11_manifest.csv"),
    out_path: Path = Path("ml/reports/india_assam_evaluation.json"),
) -> dict[str, Any]:
    """Evaluate U-Net on all 68 Assam chips AND strictly unseen 28 val/test Assam chips (zero train overlap)."""
    if not checkpoint_path.exists():
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")

    device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    payload = torch.load(checkpoint_path, map_location=device)
    cfg = payload.get("config", {})
    model_cfg = cfg.get("model", {})
    data_cfg = cfg.get("data", {})

    model = UNet(
        in_channels=int(model_cfg.get("in_channels", 3)),
        num_classes=int(model_cfg.get("num_classes", 2)),
        base_channels=int(model_cfg.get("base_channels", 32)),
    ).to(device)
    model.load_state_dict(payload["model_state_dict"])
    model.eval()

    digest = hashlib.sha256(checkpoint_path.read_bytes()).hexdigest()[:16]
    image_size = int(data_cfg.get("image_size", 256))

    holdout_test = load_manifest(holdout_manifest_path, split="test")
    india_all_68 = [s for s in holdout_test if s.event_id == "India_Assam_2016"]

    # Identify which India chips were in canonical flood_train_data so we can report strictly unseen chips separately
    canonical_train_names = {
        s.image_path.name
        for s in load_manifest(canonical_manifest_path, split="train")
        if s.event_id == "India"
    }
    india_unseen_28 = [s for s in india_all_68 if s.image_path.name not in canonical_train_names]

    report = {
        "region": "Assam, India (Brahmaputra Basin, 2016-08-12)",
        "checkpoint_path": str(checkpoint_path),
        "weights_digest": digest,
        "device": str(device),
        "mps_available": bool(torch.backends.mps.is_available()),
        "image_size": image_size,
        "disclosure": (
            "The baseline checkpoint was trained on Sen1Floods11 canonical flood_train_data.csv (which contains 40 India chips). "
            "Accordingly, both all 68 local Assam chips and the strictly unseen 28 Assam val/test chips are reported separately."
        ),
        "india_all_68_chips": _run_eval_subset(model, india_all_68, device, image_size=image_size),
        "india_unseen_28_chips": _run_eval_subset(model, india_unseen_28, device, image_size=image_size),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    res = evaluate_india_assam()
    print(json.dumps(res, indent=2))
