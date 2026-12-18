"""Isolated CPU inference. Input is a single uploaded file via stdin."""

import base64
import io
import json
import sys

import av
import numpy as np
import onnxruntime as ort  # type: ignore[import-untyped]
from PIL import Image, ImageOps, ImageStat

from .model import MODEL, verified

LABELS = {
    1: "Велосипед",
    24: "Рюкзак",
    25: "Зонт",
    26: "Сумка",
    27: "Галстук",
    28: "Чемодан",
    29: "Фрисби",
    30: "Лыжи",
    31: "Сноуборд",
    32: "Мяч",
    36: "Скейтборд",
    37: "Доска для сёрфинга",
    38: "Ракетка",
    39: "Бутылка",
    40: "Бокал",
    41: "Чашка",
    42: "Вилка",
    43: "Нож",
    44: "Ложка",
    45: "Миска",
    56: "Стул",
    57: "Диван",
    58: "Комнатное растение",
    59: "Кровать",
    60: "Стол",
    61: "Унитаз",
    62: "Телевизор",
    63: "Ноутбук",
    64: "Мышь",
    65: "Пульт",
    66: "Клавиатура",
    67: "Телефон",
    68: "Микроволновая печь",
    69: "Духовка",
    70: "Тостер",
    71: "Раковина",
    72: "Холодильник",
    73: "Книга",
    74: "Часы",
    75: "Ваза",
    76: "Ножницы",
    77: "Мягкая игрушка",
    78: "Фен",
    79: "Зубная щётка",
}


def frames(data, kind):
    stream = io.BytesIO(data)
    if kind == "photo":
        with Image.open(stream, formats=["PNG", "JPEG", "WEBP"]) as img:
            if img.width * img.height > 25000000:
                raise ValueError("Oversize")
            yield 0, ImageOps.exif_transpose(img).convert("RGB")
        return
    if data[4:8] != b"ftyp" and not data.startswith(b"\x1aE\xdf\xa3"):
        raise ValueError("Unsupported video")
    with av.open(
        stream,
        mode="r",
        format="mov" if data[4:8] == b"ftyp" else "matroska",
        options={"protocol_whitelist": "pipe", "enable_drefs": "0"},
    ) as video:
        track = video.streams.video[0]
        if track.codec_context.width * track.codec_context.height > 4096 * 2160:
            raise ValueError("Oversize")
        target = 0
        for index, frame in enumerate(video.decode(track)):
            time = int(1000 * (frame.time or 0))
            if index == 0 or time >= target:
                yield time, frame.to_image()
                target = time + 2000
            if target >= 24000 or index >= 1500:
                break


def overlap(a, b):
    w, h = np.maximum(0, np.minimum(a[2:], b[2:]) - np.maximum(a[:2], b[:2]))
    return w * h / max(1, np.prod(a[2:] - a[:2]) + np.prod(b[2:] - b[:2]) - w * h)


class Detector:
    def __init__(self):
        if not verified():
            raise RuntimeError("Model unavailable")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            str(MODEL), opts, providers=["CPUExecutionProvider"]
        )
        anchors = [
            (x, y, s)
            for s in (8, 16, 32)
            for y in range(416 // s)
            for x in range(416 // s)
        ]
        self.grid = np.asarray(anchors)

    def detect(self, image):
        scale = 416 / max(image.size)
        resized = image.resize(tuple(max(1, int(s * scale)) for s in image.size))
        data = np.full((416, 416, 3), 114, dtype=np.float32)
        data[: resized.height, : resized.width] = np.asarray(resized)[:, :, ::-1]
        output = self.session.run(
            None, {self.session.get_inputs()[0].name: data.transpose(2, 0, 1)[None]}
        )[0][0]
        scores = output[:, 4] * output[:, 5:].max(axis=1)
        keep: list[tuple[str, np.ndarray]] = []
        for idx in scores.argsort()[::-1]:
            if scores[idx] < 0.32 or len(keep) >= 20:
                break
            pred = output[idx]
            label = LABELS.get(int(pred[5:].argmax()))
            if not label:
                continue
            anchor = self.grid[idx]
            center = (anchor[:2] + pred[:2]) * anchor[2] / scale
            radius = np.exp(pred[2:4]) * anchor[2] / (2 * scale)
            rect = np.concatenate(
                [
                    np.maximum(0, center - radius),
                    np.minimum(image.size, center + radius),
                ]
            ).astype(int)
            if np.any(rect[2:] <= rect[:2]) or any(
                label == old and overlap(rect, box) > 0.45 for old, box in keep
            ):
                continue
            keep.append((label, rect))
            yield label, float(scores[idx]), rect.tolist()


def analyze(data, kind):
    detector = Detector()
    results = []
    warnings = set()
    count = 0
    for timestamp, image in frames(data, kind):
        count += 1
        gray = image.convert("L")
        gray.thumbnail((512, 512))
        if ImageStat.Stat(gray).mean[0] < 50:
            warnings.add("Темно. Добавьте освещение.")
        if (
            np.abs(np.diff(np.asarray(gray, dtype=float), axis=0)).sum()
            / max(1, gray.width * gray.height)
            < 3
        ):
            warnings.add("Мало деталей. Проверьте резкость.")
        for label, score, rect in detector.detect(image):
            crop = image.crop(tuple(rect))
            crop.thumbnail((240, 240))
            buf = io.BytesIO()
            crop.save(buf, format="JPEG")
            results.append(
                {
                    "name": label,
                    "score": round(score, 4),
                    "rect": rect,
                    "time_ms": timestamp,
                    "crop": base64.b64encode(buf.getvalue()).decode(),
                }
            )
    if not count:
        raise ValueError("No frames")
    return {"frames": count, "warnings": sorted(warnings), "proposals": results}


if __name__ == "__main__":
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30))
    print(json.dumps(analyze(sys.stdin.buffer.read(), sys.argv[1])))
