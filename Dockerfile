FROM python:3.12-slim
WORKDIR /app
RUN --mount=type=secret,id=ca,target=/tmp/ca.pem PIP_CERT="$(if test -f /tmp/ca.pem; then echo /tmp/ca.pem; else echo /etc/ssl/certs/ca-certificates.crt; fi)" pip install --no-cache-dir uv==0.13.9
COPY pyproject.toml uv.lock ./
RUN --mount=type=secret,id=ca,target=/tmp/ca.pem SSL_CERT_FILE="$(if test -f /tmp/ca.pem; then echo /tmp/ca.pem; else echo /etc/ssl/certs/ca-certificates.crt; fi)" uv sync --locked --no-dev
COPY backend/model.py backend/model.py
RUN --mount=type=secret,id=ca,target=/tmp/ca.pem SSL_CERT_FILE="$(if test -f /tmp/ca.pem; then echo /tmp/ca.pem; else echo /etc/ssl/certs/ca-certificates.crt; fi)" python backend/model.py
COPY backend backend
CMD [".venv/bin/uvicorn","backend.main:app","--host","0.0.0.0","--no-access-log"]
