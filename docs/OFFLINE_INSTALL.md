# Offline Installation Guide (MacBook Air M4, 16 GB)

## 1. Online Setup Phase (One-Time)
```bash
# Python 3.12 virtual environment
python3.12 -m venv .venv
.venv/bin/pip install -e "backend[dev]" -r ml/requirements.txt

# Frontend dependencies
cd frontend && npm install && npm run build && cd ..

# Local Ollama models (recommended lightweight targets)
ollama pull qwen2.5-coder:7b-instruct-q4_K_M
ollama pull nomic-embed-text
```

## 2. Offline Verification
Disconnect Wi-Fi / networking and run:
```bash
.venv/bin/python -m pytest -v backend/tests/test_end_to_end.py
. .venv/bin/activate && ./scripts/run_dev.sh
```

