#!/bin/sh
set -eu
cd "$(dirname "$0")"
docker compose up -d --build --wait
echo "MOVIQUBE   http://localhost:8000/"
