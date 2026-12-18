"""Download the official YOLOX Tiny release, pinning the artifact digest."""

import hashlib
from pathlib import Path
from urllib.request import urlopen

MODEL = Path(__file__).with_name("yolox_tiny.onnx")
URL = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_tiny.onnx"
SHA = "427cc366d34e27ff7a03e2899b5e3671425c262ea2291f88bb942bc1cc70b0f7"


def verified():
    return MODEL.exists() and hashlib.sha256(MODEL.read_bytes()).hexdigest() == SHA


if __name__ == "__main__" and not verified():
    with urlopen(URL, timeout=90) as response:
        data = response.read(21000000)
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("Invalid YOLOX checksum")
    MODEL.write_bytes(data)
