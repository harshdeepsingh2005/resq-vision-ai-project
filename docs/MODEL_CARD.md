# Model Card — `unet_flood_baseline` (`v0.1.0`)

- **Architecture:** 4-stage U-Net (`base_channels=32`, `in_channels=3`, `num_classes=2`)
- **Classes:** `0: background`, `1: flood_water` (`ignore_index=255` for `-1` NoData pixels)
- **Current State:** `evaluated` (checkpoint: `ml/checkpoints/unet_flood_baseline.pt`, digest `4e6a509f7517d458`)
- **Training Dataset:** `Sen1Floods11 v1.1 HandLabeled` (252 train / 89 val / 105 test Sentinel-1 SAR chips, 25 epochs, CrossEntropy + Soft Dice loss, CosineAnnealingLR)
- **Held-Out Test Metrics (`105` chips):**
  - **Mean IoU:** `0.7944` | **Mean Dice / F1:** `0.8782`
  - **Flood Water (`class_1`) IoU:** `0.6511` | **Dice/F1:** `0.7887` | **Precision:** `0.7706` | **Recall:** `0.8076`
  - **Background (`class_0`) IoU:** `0.9376` | **Dice/F1:** `0.9678`
  - **Confusion Matrix (`[[TN, FP], [FN, TP]]`):** `[[4909598, 181552], [145293, 610029]]`
- **Intended Use:** Academic flood-extent semantic segmentation on Sentinel-1 SAR / aerial tiles.
- **Out-of-Scope:** Water depth, velocity, structural damage, casualty estimation, or autonomous dispatch.
