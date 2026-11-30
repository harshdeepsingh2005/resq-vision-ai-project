# 03 — Datasets and Data Governance

## 1. Dataset selection principle

Choose datasets based on the exact prediction task and labels available. A dataset for flood segmentation does not automatically support building-damage classification, person detection or road-blockage detection.

Before use, record:
- official dataset name and source URL
- publisher/maintainer
- version and download date
- licence and permitted use
- image count and annotation count
- geographic/event coverage
- label taxonomy
- resolution and image modality
- known class imbalance
- train/validation/test split method
- known limitations

## 2. Candidate dataset families to investigate

These are candidate sources to verify, not a guarantee that every dataset is currently accessible or suitable.

### xBD / xView2
Potential use: pre- and post-disaster satellite imagery and building damage assessment.
Check: access terms, event split, label definitions, imagery licensing and whether the chosen release supports the intended task.

### Flood segmentation datasets
Investigate research datasets such as Sen1Floods11 and other openly available flood extent datasets.
Potential use: flood-water segmentation from satellite imagery.
Check: sensor modality, geographic distribution, label quality and licence.

### RescueNet
Potential use: post-disaster aerial imagery segmentation, depending on the selected release and label definitions.
Check: original publication, dataset licence, class labels and usage conditions.

### OpenStreetMap
Potential use: contextual roads, buildings and place features.
Important: OSM data has ODbL attribution/share-alike obligations. Review current terms before using or redistributing derived data.

### Authoritative guidance corpus
Potential sources to investigate:
- National Disaster Management Authority (India) guidance and plans.
- National Disaster Response Force public guidance.
- UN Office for Disaster Risk Reduction resources.
- World Meteorological Organization material.
- FEMA public guidance where relevant.
- Peer-reviewed research papers with appropriate access and citation.

Do not scrape or ingest documents without checking terms and provenance.

## 3. MVP dataset strategy

Recommended first vertical:
- Select one flood segmentation dataset with clear licence and labels.
- Train one segmentation baseline.
- Optionally use a separate, clearly labelled object-detection dataset for vehicles/structures only if it is genuinely relevant.
- Avoid mixing incompatible labels into one model.
- Use synthetic examples only for interface testing, clearly marked as synthetic.

## 4. Data splitting

Preferred:
- Split by disaster event, geographic region or acquisition scene where metadata allows.
- Avoid near-duplicate tiles across train and test.
- Keep a fixed held-out test set.
- Fit normalisation and augmentation decisions using training data only.
- Do not repeatedly tune against the test set.

Record random seeds and split manifests.

## 5. Image preprocessing

- Preserve original image.
- Record dimensions, channels, bit depth and source metadata.
- Convert formats only in a derived copy.
- Apply the same normalisation at train and inference time.
- Resize or tile high-resolution imagery with documented overlap.
- Preserve georeferencing where available.
- Do not infer GPS coordinates from image content.

## 6. Annotation governance

- Preserve original annotation files.
- Document class mapping and ignored labels.
- Record any manual corrections.
- Have a second review for a sample where possible.
- Track inter-annotator disagreement if multiple annotators exist.
- Mark uncertain labels rather than forcing a class.

## 7. Privacy and sensitive imagery

- Avoid collecting identifiable faces or personal documents.
- Do not run face recognition.
- Blur faces and vehicle registration plates in demo imagery when practical.
- Restrict access to original media.
- Use public or consented data for academic demonstrations.
- Define retention and deletion procedures.

## 8. Dataset register template

| Field | Value |
|---|---|
| Dataset ID | `DATASET-...` |
| Name/version | |
| Source URL | |
| Licence | |
| Download date | |
| Task | |
| Modality | |
| Classes | |
| Number of samples | |
| Split strategy | |
| Known limitations | |
| Citation | |

## 9. Rule

Never fabricate dataset statistics, labels, geographic coordinates, model performance or source citations. If a detail is unknown, record it as unknown and verify it before training.
