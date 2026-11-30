#!/usr/bin/env bash
set -euo pipefail

echo "Starting ResQ-Vision AI backend on http://127.0.0.1:8000"
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000 &
BACK_PID=$!

echo "Starting ResQ-Vision AI frontend on http://localhost:5173"
(cd frontend && npm run dev) &
FRONT_PID=$!

trap "kill $BACK_PID $FRONT_PID 2>/dev/null || true" EXIT
wait

