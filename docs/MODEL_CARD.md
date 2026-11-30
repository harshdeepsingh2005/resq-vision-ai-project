# Model Card — `unet_flood_baseline` (`v0.1.0`)

- **Architecture:** 4-stage U-Net (`base_channels=32`, `in_channels=3`, `num_classes=2`)
- **Classes:** `0: background`, `1: flood_water`
- **Current State:** `untrained` (no checkpoint weights trained yet; awaiting real dataset download)
- **Intended Use:** Academic flood-extent semantic segmentation on satellite/aerial tiles.
- **Out-of-Scope:** Water depth, velocity, structural damage, casualty estimation, or autonomous dispatch.
