# 18 — Model Card and Dataset Card Templates

## 1. Model card template

### Model identity
- Model name:
- Version:
- Task:
- Architecture:
- Framework/version:
- Weight digest:
- Training date:

### Intended use
- Intended academic use:
- Supported input modality:
- Supported classes:
- Intended users:

### Out-of-scope use
- Real emergency command:
- Public evacuation decisions:
- Medical diagnosis:
- Person identification:
- Any unsupported hazard/task:

### Training data
- Dataset names and versions:
- Licences:
- Geographic coverage:
- Event split:
- Preprocessing:
- Augmentation:

### Evaluation
- Test protocol:
- Metrics:
- Results:
- Confidence calibration:
- Error analysis:

### Limitations
- Domain shift:
- Image quality:
- Occlusion/cloud/shadow:
- Label uncertainty:
- Known failure cases:

### Human oversight
- Review procedure:
- Correction process:
- Escalation/stop conditions:

## 2. Dataset card template

### Dataset identity
- Name:
- Version:
- Publisher:
- Official URL:
- Licence:
- Download date:
- Citation:

### Composition
- Number of images:
- Image modality:
- Resolution:
- Geographic regions:
- Disaster events:
- Classes/labels:

### Collection and annotation
- Collection method:
- Annotation method:
- Known annotator limitations:
- Missing metadata:

### Intended use and restrictions
- Intended task:
- Prohibited or unsupported use:
- Redistribution conditions:

### Processing
- Filtering:
- Transformations:
- Split strategy:
- Duplicate/leakage checks:

### Known limitations
- Representation gaps:
- Class imbalance:
- Geographic bias:
- Sensor differences:
- Label noise:

## 3. Completion rule

Do not leave template fields filled with guesses. Use `Not yet verified` until evidence is collected.
