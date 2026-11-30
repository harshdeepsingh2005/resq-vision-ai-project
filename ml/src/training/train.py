"""Reproducible U-Net training script for flood-extent semantic segmentation."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
import yaml

from ml.src.datasets.flood_dataset import FloodSegmentationDataset, load_manifest
from ml.src.evaluation.evaluate import compute_segmentation_metrics
from ml.src.models.unet import UNet


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def select_device() -> torch.device:
    if torch.backends.mps.is_available():
        return torch.device("mps")
    if torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("cpu")


def train(config_path: Path, manifest_path: Path) -> dict[str, object]:
    with config_path.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    set_seed(int(cfg["training"]["seed"]))
    device = select_device()

    train_samples = load_manifest(manifest_path, split="train")
    val_samples = load_manifest(manifest_path, split="val")
    if not train_samples or not val_samples:
        raise ValueError("Manifest must contain both 'train' and 'val' split samples.")

    image_size = int(cfg["data"]["image_size"])
    batch_size = int(cfg["training"]["batch_size"])

    train_loader = DataLoader(
        FloodSegmentationDataset(train_samples, image_size=image_size, augment=True),
        batch_size=batch_size,
        shuffle=True,
    )
    val_loader = DataLoader(
        FloodSegmentationDataset(val_samples, image_size=image_size, augment=False),
        batch_size=batch_size,
        shuffle=False,
    )

    model = UNet(
        in_channels=int(cfg["model"]["in_channels"]),
        num_classes=int(cfg["model"]["num_classes"]),
        base_channels=int(cfg["model"]["base_channels"]),
    ).to(device)

    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=float(cfg["training"]["learning_rate"]),
        weight_decay=float(cfg["training"]["weight_decay"]),
    )

    best_val_iou = -1.0
    checkpoint_path = Path(cfg["training"]["checkpoint_path"])
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    history: list[dict[str, float]] = []

    for epoch in range(1, int(cfg["training"]["epochs"]) + 1):
        model.train()
        running_loss = 0.0
        for images, masks in train_loader:
            images, masks = images.to(device), masks.to(device)
            optimizer.zero_grad()
            logits = model(images)
            loss = criterion(logits, masks)
            loss.backward()
            optimizer.step()
            running_loss += float(loss.item())

        model.eval()
        all_logits = []
        all_masks = []
        with torch.no_grad():
            for images, masks in val_loader:
                logits = model(images.to(device)).cpu()
                all_logits.append(logits)
                all_masks.append(masks)

        val_metrics = compute_segmentation_metrics(
            torch.cat(all_logits, dim=0),
            torch.cat(all_masks, dim=0),
            num_classes=int(cfg["model"]["num_classes"]),
        )
        epoch_record = {
            "epoch": float(epoch),
            "train_loss": round(running_loss / max(len(train_loader), 1), 4),
            "val_mean_iou": val_metrics["mean_iou"],
            "val_flood_iou": val_metrics["class_1_iou"],
        }
        history.append(epoch_record)

        if val_metrics["mean_iou"] > best_val_iou:
            best_val_iou = val_metrics["mean_iou"]
            torch.save(
                {
                    "model_state_dict": model.state_dict(),
                    "config": cfg,
                    "val_metrics": val_metrics,
                    "epoch": epoch,
                },
                checkpoint_path,
            )

    digest = hashlib.sha256(checkpoint_path.read_bytes()).hexdigest()[:16]
    summary = {
        "checkpoint_path": str(checkpoint_path),
        "weights_digest": digest,
        "best_val_mean_iou": best_val_iou,
        "history": history,
    }
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train U-Net flood segmentation baseline")
    parser.add_argument("--config", type=Path, default=Path("ml/configs/unet_flood_baseline.yaml"))
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    result = train(args.config, args.manifest)
    print(json.dumps(result, indent=2))

