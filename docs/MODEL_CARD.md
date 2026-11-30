# Model Card — `unet_flood_baseline` (`v0.1.0`)

- **Architecture:** 4-stage U-Net (`base_channels=32`, `in_channels=3`, `num_classes=2`)
- **Classes:** `0: background`, `1: flood_water` (`ignore_index=255` for `-1` NoData pixels)
- **Current State:** `evaluated` (checkpoint: `ml/checkpoints/unet_flood_baseline.pt`, digest `284e0a212a79e215`)
- **Training Dataset:** `Sen1Floods11 v1.1 HandLabeled` (252 train / 89 val / 105 test Sentinel-1 SAR chips, 10 epochs)
- **Held-Out Test Metrics (`105` chips):**
  - **Mean IoU:** `0.7838` | **Mean Dice / F1:** `0.8706`
  - **Flood Water (`class_1`) IoU:** `0.6316` | **Dice/F1:** `0.7742` | **Precision:** `0.7829` | **Recall:** `0.7656`
  - **Background (`class_0`) IoU:** `0.9360` | **Dice/F1:** `0.9669`
  - **Confusion Matrix (`[[TN, FP], [FN, TP]]`):** `[[4930824, 160326], [177032, 578290]]`
- **Intended Use:** Academic flood-extent semantic segmentation on Sentinel-1 SAR / aerial tiles.
- **Out-of-Scope:** Water depth, velocity, structural damage, casualty estimation, or autonomous dispatch.
