"""Photo uploads (whiteboard / notebook pictures): normalise to a compact JPEG for storage."""
from __future__ import annotations

import io

MAX_SIDE = 2000          # px on the long side – sharp enough to read a board, small enough for a free DB
JPEG_QUALITY = 82
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".heic", ".heif", ".bmp", ".gif", ".tif", ".tiff"}

try:  # iPhone photos
    from pillow_heif import register_heif_opener
    register_heif_opener()
except Exception:  # pragma: no cover - optional
    pass


class ImageError(ValueError):
    pass


def normalize(raw: bytes) -> tuple[bytes, int, int]:
    """Any common photo format → upright, resized RGB JPEG. Returns (jpeg_bytes, width, height)."""
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
    except (UnidentifiedImageError, OSError) as e:
        raise ImageError("Resim okunamadı (desteklenenler: JPG, PNG, HEIC, WEBP)") from e
    im = ImageOps.exif_transpose(im)  # phone photos carry their rotation in EXIF
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    elif im.mode != "RGB":
        im = im.convert("RGB")
    im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)
    return out.getvalue(), im.width, im.height
