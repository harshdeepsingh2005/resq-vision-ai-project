# 19 — Offline Ollama and Lightweight Runtime Specification

## 1. Non-negotiable deployment requirement

ResQ-Vision AI must run fully offline after initial setup. The normal application path must not call OpenAI, Gemini, Anthropic, Hugging Face hosted inference, cloud GPU endpoints, remote embedding APIs, hosted vector databases, web search, online geocoding or remote routing APIs.

The local machine is the inference and data-processing environment.

**Important distinction:** Ollama is the local runtime for supported LLMs, vision-language models and embedding models. It is not a general-purpose training framework for U-Net or YOLO. The CV coursework component must use local PyTorch/torchvision or ONNX Runtime, with weights stored on disk.

## 2. Local runtime topology

```text
                 OFFLINE MACBOOK AIR M4
┌─────────────────────────────────────────────────────────────┐
│ React UI (localhost)                                         │
│   │                                                         │
│ FastAPI (localhost)                                          │
│   ├── PyTorch/ONNX CV inference ── local U-Net weights       │
│   ├── LangGraph orchestrator                                 │
│   │    ├── Assessment node ─────────┐                        │
│   │    ├── Guidance/RAG node ───────┤                        │
│   │    ├── Geo analysis node ───────┤                        │
│   │    └── Planning node ───────────┤                        │
│   │                                 ▼                        │
│   ├── Ollama localhost:11434 ── local instruct model         │
│   ├── Ollama embeddings ─────── local embedding model        │
│   ├── Optional Ollama VLM ───── local image-language model   │
│   ├── FAISS/Chroma local index                               │
│   ├── SQLite/PostgreSQL local database                       │
│   ├── Local files and reports                                │
│   └── Local GeoJSON/raster/map assets                        │
└─────────────────────────────────────────────────────────────┘
```

## 3. Model roles and lightweight targets

Treat these as role profiles, not mandatory model tags. Model names and tags change; verify the exact available Ollama tag before installation and record it in the project manifest.

| Role | Runtime | Recommended size target | Requirement |
|---|---|---:|---|
| Agent reasoning / report drafting | Ollama | 3B–4B quantised | Must follow structured output contract |
| Embeddings for RAG | Ollama | Small embedding model | Local vector generation |
| Optional image Q&A | Ollama VLM | 2B–4B class if available | Optional; do not load alongside every other model |
| Flood segmentation | PyTorch/ONNX | Compact U-Net | Main evaluated CV model |
| Optional object detection | PyTorch/ONNX | Nano/small model | Stretch goal; load on demand |

A small language model can orchestrate tools and produce concise structured drafts. It must not be trusted to infer pixels or replace the segmentation model.

## 4. Memory budget policy for 16 GB unified memory

The system should avoid keeping multiple large models resident at once.

Suggested operational policy:
- Keep the primary instruct model small and quantised.
- Keep embedding model calls short and batch documents during indexing.
- Make the VLM optional and invoke it only when needed.
- Unload or avoid simultaneous residency of VLM and chat model if memory pressure occurs.
- Run CV inference with small batches and moderate image tiles.
- Avoid loading several CV checkpoints at application startup.
- Keep browser tabs and other memory-heavy applications closed during the demo.
- Record actual memory use with Activity Monitor and a repeatable workload; do not claim an assumed footprint as measured fact.

Suggested target is a single active chat model plus the CV model, with embeddings loaded only for indexing/query operations as supported by the local setup. Adjust based on measured memory pressure.

## 5. Ollama setup contract

Install Ollama for macOS during the connected setup phase. Then:
1. Pull the chosen small instruct model.
2. Pull the chosen embedding model.
3. Optionally pull a small vision-language model if the product needs local image Q&A.
4. Run a local smoke test for each model.
5. Record exact model tags, quantisation, Ollama version and test date.
6. Confirm the model files exist locally.
7. Disconnect networking and repeat the tests.

Do not hard-code an unverified model tag in application logic. Configure tags through environment variables and check installed model inventory at startup.

Example environment:

```env
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_CHAT_MODEL=<exact-installed-instruct-tag>
OLLAMA_EMBED_MODEL=<exact-installed-embedding-tag>
OLLAMA_VISION_MODEL=<optional-exact-installed-vlm-tag>
MODEL_PROVIDER=ollama
ALLOW_REMOTE_INFERENCE=false
ALLOW_AUTO_MODEL_PULL=false
```

Placeholders must be replaced with verified installed tags. Never commit credentials or machine-specific secrets.

## 6. Ollama model selection process

Evaluate candidate models on the actual M4 rather than selecting only by benchmark claims.

For each candidate:
- Does the exact tag run through Ollama?
- Does it fit memory without severe swapping?
- Can it return schema-conforming JSON?
- Does it correctly identify missing facts?
- Does it obey the no-dispatch/no-public-alert policy?
- Is its response latency acceptable?
- Is its licence compatible with the project?
- Can it operate without network after pull?

Create a local benchmark set of 15–30 fictional incident scenarios. Compare schema validity, factual consistency, citation fidelity, refusal of unsafe actions, latency and memory use.

## 7. CV model strategy for lightweight local operation

Primary task: flood segmentation.

Start with a compact U-Net:
- small encoder/backbone
- input tiles sized to fit memory
- batch size 1–4
- mixed precision only after verifying backend stability
- early stopping based on validation metric
- save best checkpoint locally
- use ONNX export only after validating numerical consistency

For the MVP, do not simultaneously run U-Net, YOLO, a large VLM and an LLM. Add object detection only after the segmentation pipeline is stable.

## 8. Local RAG

- Store source documents under a local knowledge directory.
- Keep metadata and source URLs/citations in the local database.
- Generate embeddings through Ollama's local embedding endpoint.
- Store vectors in FAISS or Chroma with persistence on local disk.
- Do not call a hosted vector database.
- Build the index before offline operation.
- If the embedding model is unavailable, return a clear error rather than switching to a remote provider.
- Do not send retrieved passages outside the local machine.

## 9. Local geospatial capability

Offline map support requires local data:
- Use local GeoJSON, GeoPackage, raster files or downloaded map tiles with suitable licence.
- Do not depend on OpenStreetMap tile servers at runtime.
- Do not use online geocoding or routing.
- If local road network data is absent, omit routing and show only the incident point/available layers.
- Label all map data with source, date and coverage.
- A route computed from local road data is not proof of passability or safety.

## 10. Offline acceptance gate

The release is not considered offline-ready until all of these pass with network disconnected:
- application starts
- Ollama local chat inference works
- embedding query works
- CV inference works
- RAG retrieval works
- agent workflow completes
- database read/write works
- local map layers render
- report export works
- no hidden external HTTP request is required

## 11. Prohibited fallback behaviour

Never silently:
- switch to a cloud LLM
- switch to a hosted embedding API
- fetch model weights on application startup
- query web search for guidance
- fetch online map tiles
- geocode an address through a remote service
- upload incident imagery to an external provider

When a local component is missing, display a clear setup-required status.
