@echo off
cd /d "%~dp0"
echo First launch downloads Qwen3 - 1.1 GB - and Docker images. Please wait.
docker compose up -d --build --wait
if errorlevel 1 (
  echo Start Docker Desktop and try again. See the error above.
  pause
  exit /b 1
)
start "" "http://localhost:8000/"
