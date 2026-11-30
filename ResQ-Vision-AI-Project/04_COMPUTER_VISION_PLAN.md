# 04 — Deep Learning for Computer Vision Plan

## 1. Academic purpose

This module must demonstrate actual deep-learning work: dataset preparation, model architecture, training or fine-tuning, validation, testing, visualisation and error analysis.

A pretrained inference-only demo is not sufficient evidence of a substantial deep-learning component.

## 2. Recommended MVP task

**Primary task:** flood-extent semantic segmentation.

Input: satellite or aerial image supported by the selected dataset.  
Output: pixel-level mask for the dataset's defined classes, such as water/flood and background, only where those labels exist.

This task gives a clear, demonstrable CV output and can be evaluated with segmentation metrics.

## 3. Secondary tasks (stretch goals)

- Building damage classification using an appropriate labelled dataset.
- Object detection for vehicles or infrastructure if a relevant labelled dataset is available.
- Pre/post-event change detection.
- Landslide or fire classification with separately sourced data and a task-specific model.

Do not imply that the flood model detects all four disaster types.

## 4. Model candidates

### Segmentation
- U-Net: strong, understandable baseline.
- DeepLabV3+: comparison architecture if time/compute allow.
- SegFormer: transformer-based extension if resources and dataset size permit.

### Classification
- ResNet-18/50 or EfficientNet-B0 as a baseline, depending on compute.
- Transfer learning with a frozen backbone followed by selective fine-tuning.

### Detection
- YOLO family model for a separate detection dataset and taxonomy.
- Pin the exact model version and licence; verify use terms before distribution.

## 5. Training workflow

1. Inspect dataset and labels.
2. Create a dataset manifest.
3. Create event/region-aware splits.
4. Visualise image-mask pairs.
5. Implement preprocessing and augmentation.
6. Train a small baseline.
7. Track loss and metrics per epoch.
8. Save best checkpoint based on validation metric.
9. Evaluate once on held-out test data.
10. Generate qualitative predictions and error analysis.
11. Record hardware, library versions, seeds and configuration.

## 6. Augmentation

Possible augmentations, subject to modality:
- horizontal/vertical flips where spatial orientation does not invalidate labels
- rotations
- random crops
- brightness/contrast changes
- mild blur/noise
- scale variation

Avoid transformations that alter geospatial meaning or create unrealistic sensor data. Apply identical geometric transforms to image and mask.

## 7. Metrics

For segmentation:
- Intersection over Union (IoU) per class
- mean IoU
- Dice/F1 score
- precision and recall per class
- confusion matrix at pixel level

For classification:
- accuracy
- macro precision, recall and F1
- per-class confusion matrix
- ROC-AUC only when appropriate to the task and class setup

For detection:
- mAP at stated IoU thresholds
- precision and recall
- per-class AP
- false-positive/false-negative review

Report class imbalance and confidence limitations. Do not compare metrics across incompatible datasets/tasks.

## 8. Inference output contract

Example shape; values are illustrative placeholders, not results:

```json
{
  "analysis_id": "analysis_123",
  "incident_id": "incident_123",
  "task": "semantic_segmentation",
  "model": {
    "name": "unet_flood_baseline",
    "version": "0.1.0"
  },
  "input": {
    "media_id": "media_123",
    "width": 1024,
    "height": 1024
  },
  "predictions": {
    "classes": [
      {
        "label": "flood_water",
        "pixel_fraction": 0.0,
        "confidence_summary": "uncalibrated_model_score"
      }
    ],
    "mask_uri": "derived/masks/example.png"
  },
  "quality_flags": ["needs_human_review"],
  "limitations": [
    "Prediction depends on dataset label definitions and image conditions."
  ]
}
```

## 9. Explainability and review

- Display overlay with adjustable opacity.
- Display class legend and model version.
- Show score semantics; do not call raw softmax values calibrated certainty.
- Allow reviewer to mark prediction correct, incorrect or uncertain.
- Keep original model output immutable; store reviewer correction separately.
- Record difficult cases for future error analysis.

## 10. Compute plan

For a MacBook Air M4 with 16 GB unified memory:
- Start with small image sizes and batch size 1–4.
- Use mixed precision only if supported and stable on the chosen backend.
- Use smaller backbones and transfer learning.
- Keep datasets and checkpoints organised to manage storage.
- Keep all required training and inference local for the submitted workflow.
- If training exceeds local capacity, reduce image size, batch size or model complexity; do not make a hosted GPU a project dependency.

## 11. Required academic artefacts

- Dataset description and licence.
- Architecture diagram.
- Training configuration.
- Loss/metric plots.
- Held-out test metrics.
- Qualitative prediction grid.
- Failure-case analysis.
- Ablation or baseline comparison if feasible.
- Model card.
