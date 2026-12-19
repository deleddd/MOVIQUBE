#!/bin/sh
set -eu
cd "$(dirname "$0")"
echo First launch downloads Qwen3 - 1.1 GB - and Docker images. Please wait.
docker compose up -d --build --wait
echo "MOVIQUBE   http://localhost:8000/"
