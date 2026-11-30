"""Segmentation evaluation metrics ignoring NoData (ignore_index=255)."""

from __future__ import annotations

from typing import Any

import torch


def compute_segmentation_metrics(
    logits: torch.Tensor,
    targets: torch.Tensor,
    num_classes: int = 2,
    ignore_index: int = 255,
) -> dict[str, Any]:
    """Compute pixel-level confusion matrix and per-class segmentation metrics."""
    preds = torch.argmax(logits, dim=1)
    valid = targets != ignore_index
    ious: list[float] = []
    dices: list[float] = []
    f1s: list[float] = []
    metrics: dict[str, Any] = {}

    for cls_id in range(num_classes):
        pred_c = (preds == cls_id) & valid
        targ_c = (targets == cls_id) & valid
        tp = int((pred_c & targ_c).sum().item())
        fp = int((pred_c & ~targ_c).sum().item())
        fn = int((~pred_c & targ_c).sum().item())
        tn = int((~(preds == cls_id) & ~(targets == cls_id) & valid).sum().item())

        denom_iou = tp + fp + fn
        iou = tp / denom_iou if denom_iou > 0 else 1.0
        denom_dice = 2 * tp + fp + fn
        dice = (2 * tp) / denom_dice if denom_dice > 0 else 1.0
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

        ious.append(iou)
        dices.append(dice)
        f1s.append(f1)
        metrics[f"class_{cls_id}_iou"] = round(iou, 4)
        metrics[f"class_{cls_id}_dice"] = round(dice, 4)
        metrics[f"class_{cls_id}_precision"] = round(precision, 4)
        metrics[f"class_{cls_id}_recall"] = round(recall, 4)
        metrics[f"class_{cls_id}_f1"] = round(f1, 4)

        if cls_id == 1:
            metrics["confusion_matrix"] = [[tn, fp], [fn, tp]]

    metrics["mean_iou"] = round(sum(ious) / len(ious), 4)
    metrics["mean_dice"] = round(sum(dices) / len(dices), 4)
    metrics["mean_f1"] = round(sum(f1s) / len(f1s), 4)
    return metrics
