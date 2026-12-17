from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any

from PIL import Image, UnidentifiedImageError

from utils.exception_handlers import BadRequestError

ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
TARGET_BYTES = 150 * 1024
MAX_DIMENSION = 1200


@dataclass
class ProcessedImage:
    data: bytes
    content_type: str
    extension: str
    width: int
    height: int
    size_bytes: int


def validate_and_process_image(file_bytes: bytes, filename: str | None = None) -> ProcessedImage:
    if not file_bytes:
        raise BadRequestError("Empty image file")
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise BadRequestError(f"Image too large. Maximum upload size is {MAX_UPLOAD_BYTES // (1024*1024)} MB")

    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(file_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_IMAGE_FORMATS:
                raise BadRequestError("Unsupported image format. Allowed: JPEG, PNG, WebP")
            # Normalize mode
            if fmt in {"JPEG"}:
                image = img.convert("RGB")
            else:
                # preserve alpha for png/webp when present
                if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                    image = img.convert("RGBA")
                else:
                    image = img.convert("RGB")

            # Resize preserving aspect ratio, no crop
            image.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.LANCZOS)

            out = _encode_webp_target(image)
            width, height = image.size
            return ProcessedImage(
                data=out,
                content_type="image/webp",
                extension="webp",
                width=width,
                height=height,
                size_bytes=len(out),
            )
    except BadRequestError:
        raise
    except UnidentifiedImageError as exc:
        raise BadRequestError("Invalid image file") from exc
    except Exception as exc:
        raise BadRequestError("Could not process image") from exc


def _encode_webp_target(image: Image.Image) -> bytes:
    # Try quality reduction first
    quality = 80
    best: bytes | None = None
    while quality >= 35:
        buf = io.BytesIO()
        image.save(buf, format="WEBP", quality=quality, method=6)
        data = buf.getvalue()
        best = data
        if len(data) <= TARGET_BYTES:
            return data
        quality -= 5

    # If still too large, reduce dimensions gradually but preserve aspect and avoid corruption.
    current = image.copy()
    min_dim = 600
    while True:
        w, h = current.size
        if max(w, h) <= min_dim:
            return best or _save_webp(current, 35)
        new_size = (max(min_dim, int(w * 0.9)), max(min_dim, int(h * 0.9)))
        if new_size == current.size:
            return best or _save_webp(current, 35)
        current = current.resize(new_size, Image.LANCZOS)
        data = _save_webp(current, 70)
        best = data
        if len(data) <= TARGET_BYTES:
            # try to improve quality a bit if possible
            for q in (75, 70, 65, 60, 55, 50, 45, 40):
                d = _save_webp(current, q)
                if len(d) <= TARGET_BYTES:
                    data = d
                else:
                    break
            return data


def _save_webp(image: Image.Image, quality: int) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format="WEBP", quality=quality, method=6)
    return buf.getvalue()
