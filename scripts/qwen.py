"""Fetch the pinned ai/qwen3:1.7b-q4_K_M GGUF blob on first start."""

import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

DIGEST = "b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897"
MODEL = Path("/models/qwen3-1.7b.gguf")


def valid(path):
    if not path.exists():
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == DIGEST


def install():
    if valid(MODEL):
        print("Qwen3 verified")
        return
    print("Downloading Qwen3 1.7B (1.11 GB)…", flush=True)
    with urlopen(
        "https://auth.docker.io/token?service=registry.docker.io&scope=repository:ai/qwen3:pull",
        timeout=60,
    ) as auth:
        token = json.load(auth)["token"]
    request = Request("https://registry-1.docker.io/v2/ai/qwen3/blobs/sha256:" + DIGEST)
    request.add_unredirected_header("Authorization", "Bearer " + token)
    partial = MODEL.with_suffix(".part")
    with urlopen(request, timeout=120) as source, partial.open("wb") as target:
        while chunk := source.read(1024 * 1024):
            target.write(chunk)
            if target.tell() % (100 * 1024 * 1024) == 0:
                print(target.tell() // (1024 * 1024), "MiB", flush=True)
    if not valid(partial):
        raise ValueError("Qwen3 checksum mismatch")
    partial.replace(MODEL)


if __name__ == "__main__":
    install()
