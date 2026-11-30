"""Segmentation evaluation metrics: per-class IoU, mean IoU, Dice/F1, precision, recall."""

from __future__ import annotations

import torch


def compute_segmentation_metrics(
    logits: torch.Tensor,
    targets: torch.Tensor,
    num_classes: int = 2,
) -> dict[str, float]:
    """Compute pixel-level confusion metrics from logits (B, C, H, W) and targets (B, H, W)."""
    preds = torch.argmax(logits, dim=1)
    ious: list[float] = []
    dices: list[float] = []
    metrics: dict[str, float] = {}

    for cls_id in range(num_classes):
        pred_c = preds == cls_id
        targ_c = targets == cls_id
        tp = int((pred_c & targ_c).sum().item())
        fp = int((pred_c & ~targ_c).sum().item())
        fn = int((~pred_c & targ_c).sum().item())

        denom_iou = tp + fp + fn
        iou = tp / denom_iou if denom_iou > 0 else 1.0
        denom_dice = 2 * tp + fp + fn
        dice = (2 * tp) / denom_dice if denom_dice > 0 else 1.0
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0

        ious.append(iou)
        dices.append(dice)
        metrics[f"class_{cls_id}_iou"] = round(iou, 4)
        metrics[f"class_{cls_id}_dice"] = round(dice, 4)
        metrics[f"class_{cls_id}_precision"] = round(precision, 4)
        metrics[f"class_{cls_id}_recall"] = round(recall, 4)

    metrics["mean_iou"] = round(sum(ious) / len(ious), 4)
    metrics["mean_dice"] = round(sum(dices) / len(dices), 4)
    return metrics

