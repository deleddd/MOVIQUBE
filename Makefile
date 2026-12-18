export UV_CACHE_DIR ?= /tmp/moviqube-uv
export PATH := $(CURDIR)/.venv/bin:$(PATH)

setup:
	uv sync --locked
	python -m backend.model
	docker compose up -d --wait db

check:
	ruff format --check backend
	ruff check backend
	mypy backend
	python -m pytest -q backend

run:
	uvicorn backend.main:app --no-access-log
