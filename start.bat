@echo off
cd /d "%~dp0"
docker compose up -d --build --wait
if errorlevel 1 (
  echo Start Docker Desktop and try again. See the error above.
  pause
  exit /b 1
)
start "" "http://localhost:8000/"
