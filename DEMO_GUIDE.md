# ResQ-Vision AI — Demonstration Guide

## 1. Start the Offline Workstation
```bash
. .venv/bin/activate
./scripts/run_dev.sh
```
Open `http://localhost:5173`. Toggle Dark/Light mode in the top header as needed.

## 2. End-to-End Walkthrough
1. **Command Centre:** Verify live incident counts, U-Net readiness (`untrained` until a checkpoint is trained), and local Ollama status.
2. **Incident Operations:** Click **Create Incident**, enter a flood incident title, optional WGS84 coordinates, and narrative, then click **Create & Open Workspace**.
3. **Imagery & Vision Analysis:** Upload a PNG/JPEG/TIFF tile in the left panel, open **Imagery**, and click **Run U-Net**. Open **Vision** to inspect the translucent flood mask, opacity slider, `maturity_state` badge, and submit an immutable human review (`Confirm` / `Flag Uncertain` / `Mark Incorrect`).
4. **Geospatial Intelligence:** Open module **3. Geospatial Intel** to upload a local `.geojson`, `.gpkg`, or `.tif` layer and inspect its CRS and bounding box.
5. **AI Assessment (8 Agents):** Click **Run 8-Agent Assessment** in the incident header, then open the **AI Assessment** tab to expand each of the 8 executed agent nodes, inspect provenance-tagged evidence items, and review retrieved RAG citations.
6. **Human Review & Report Export:** Click **Approve Assessment** → **Generate Report Draft**, then open **Reports** to approve the report and export **PDF**, **JSON**, or **Markdown**.

