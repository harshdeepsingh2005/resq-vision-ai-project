# 13 — Repository Structure and Development Setup

## 1. Suggested repository

```text
resq-vision-ai/
├── README.md
├── docs/
│   ├── architecture/
│   ├── datasets/
│   ├── experiments/
│   └── safety/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   │   ├── cv/
│   │   │   ├── rag/
│   │   │   ├── agents/
│   │   │   └── geospatial/
│   │   └── main.py
│   ├── tests/
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── features/
│   │   └── services/
│   └── package.json
├── ml/
│   ├── configs/
│   ├── data/
│   │   ├── manifests/
│   │   └── README.md
│   ├── notebooks/
│   ├── src/
│   │   ├── datasets/
│   │   ├── models/
│   │   ├── training/
│   │   ├── evaluation/
│   │   └── inference/
│   ├── checkpoints/
│   └── reports/
├── knowledge/
│   ├── source_register.csv
│   └── README.md
├── scripts/
├── infra/
├── .env.example
└── .gitignore
```

Do not commit datasets, large weights, secrets, private imagery or generated user data.

## 2. Suggested environment

Python 3.11 or 3.12 is a reasonable starting point; verify compatibility for the selected PyTorch, geospatial and agent libraries before pinning.

Backend candidates:
- fastapi
- uvicorn
- pydantic
- sqlalchemy
- alembic
- python-multipart
- pillow
- opencv-python-headless
- torch / torchvision
- langgraph
- chosen embedding/model client
- faiss-cpu or chromadb
- geopandas / rasterio / shapely as required

Frontend:
- Node LTS compatible with selected Vite version
- React
- TypeScript
- Leaflet or another map library
- charting library only where useful

## 3. Environment variables

Example `.env.example` (never put real secrets here):

```env
APP_ENV=development
DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/resqvision
SECRET_KEY=replace_for_local_dev
MODEL_PROVIDER=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_CHAT_MODEL=your-installed-small-instruct-model
OLLAMA_EMBED_MODEL=your-installed-embedding-model
OLLAMA_VISION_MODEL=optional-installed-vision-model
ALLOW_REMOTE_INFERENCE=false
ALLOW_AUTO_MODEL_PULL=false
UPLOAD_DIR=./runtime/uploads
REPORT_DIR=./runtime/reports
MAX_UPLOAD_MB=15
```

## 4. MacBook Air M4 constraints

- Use small batch sizes and image sizes initially.
- Prefer compact model architectures.
- Avoid running model training, large local LLMs and frontend builds simultaneously if memory pressure occurs.
- Keep dataset samples and checkpoints on external storage if internal storage is limited.
- Keep training and inference local; reduce model/input/batch size if the machine reaches memory limits.
- Pin dependency versions after a minimal compatibility test.

## 5. Engineering conventions

- Type all API and agent boundaries.
- Keep CV preprocessing shared between training and inference.
- Store model configuration with every checkpoint.
- Use migrations for schema changes.
- Add tests with each feature.
- Keep secrets in environment variables.
- Use structured logs with request/workflow IDs.
- Use conventional commits or similarly clear commit messages.
