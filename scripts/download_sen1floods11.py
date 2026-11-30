"""Download the official Sen1Floods11 v1.1 HandLabeled Sentinel-1 + Label dataset from GCS."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import httpx

BUCKET = "sen1floods11"
OUT_ROOT = Path("ml/data/raw/Sen1Floods11/v1.1")
PREFIXES = [
    "v1.1/splits/flood_handlabeled/",
    "v1.1/data/flood_events/HandLabeled/LabelHand/",
    "v1.1/data/flood_events/HandLabeled/S1Hand/",
]


def list_objects(prefix: str) -> list[str]:
    names: list[str] = []
    token: str | None = None
    with httpx.Client(timeout=20.0) as client:
        while True:
            params: dict[str, str | int] = {"prefix": prefix, "maxResults": 1000}
            if token:
                params["pageToken"] = token
            resp = client.get(f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o", params=params)
            resp.raise_for_status()
            data = resp.json()
            for item in data.get("items", []):
                name = item["name"]
                if not name.endswith("/"):
                    names.append(name)
            token = data.get("nextPageToken")
            if not token:
                break
    return names


def download_one(obj_name: str) -> str:
    rel = obj_name.removeprefix("v1.1/")
    dest = OUT_ROOT / rel
    if dest.exists() and dest.stat().st_size > 0:
        return f"skip:{rel}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://storage.googleapis.com/{BUCKET}/{obj_name}"
    with httpx.Client(timeout=60.0) as client:
        resp = client.get(url)
        resp.raise_for_status()
        dest.write_bytes(resp.content)
    return f"ok:{rel}"


def main() -> None:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    all_objs: list[str] = []
    for p in PREFIXES:
        objs = list_objects(p)
        print(f"Found {len(objs)} objects under {p}")
        all_objs.extend(objs)

    done = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(download_one, name) for name in all_objs]
        for fut in as_completed(futures):
            fut.result()
            done += 1
            if done % 100 == 0 or done == len(all_objs):
                print(f"Downloaded {done}/{len(all_objs)} files")


if __name__ == "__main__":
    main()

