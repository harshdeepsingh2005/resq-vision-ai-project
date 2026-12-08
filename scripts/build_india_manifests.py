"""Generate an event-disjoint India-holdout manifest from Sen1Floods11 v1.1 HandLabeled chips."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.src.datasets.flood_dataset import validate_manifest

S1_REL = Path("../raw/Sen1Floods11/v1.1/data/flood_events/HandLabeled/S1Hand")
LBL_REL = Path("../raw/Sen1Floods11/v1.1/data/flood_events/HandLabeled/LabelHand")

# Strictly event-disjoint regional assignment so no region/event leaks across splits:
# - test: India (all 68 Assam chips) + Bolivia (15 canonical holdout chips)
# - val: Sri-Lanka + Nigeria + Somalia
# - train: Ghana + Paraguay + Mekong + Pakistan + USA + Spain
SPLIT_BY_REGION = {
    "India": "test",
    "Bolivia": "test",
    "Sri-Lanka": "val",
    "Nigeria": "val",
    "Somalia": "val",
    "Ghana": "train",
    "Paraguay": "train",
    "Mekong": "train",
    "Pakistan": "train",
    "USA": "train",
    "Spain": "train",
}


def build_india_holdout_manifest(out_path: Path) -> dict:
    s1_abs = (out_path.parent / S1_REL).resolve()
    lbl_abs = (out_path.parent / LBL_REL).resolve()

    rows: list[list[str]] = []
    for s1_file in sorted(s1_abs.glob("*_S1Hand.tif")):
        region = s1_file.name.split("_")[0]
        split = SPLIT_BY_REGION.get(region)
        if not split:
            continue
        lbl_name = s1_file.name.replace("_S1Hand.tif", "_LabelHand.tif")
        if not (lbl_abs / lbl_name).exists():
            continue
        event_id = "India_Assam_2016" if region == "India" else region
        rows.append([
            str(S1_REL / s1_file.name),
            str(LBL_REL / lbl_name),
            event_id,
            split,
            "sar_dual_pol",
        ])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["image_path", "mask_path", "event_id", "split", "modality"])
        writer.writerows(rows)

    return validate_manifest(out_path)


if __name__ == "__main__":
    import json

    target = Path("ml/data/manifests/sen1floods11_india_holdout_manifest.csv")
    report = build_india_holdout_manifest(target)
    print(json.dumps(report, indent=2))
