import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_SIDE_PX = 1024
JPEG_QUALITY = 85


class ImageRejectedError(Exception):
    """Raised when an upload fails validation. Carries the HTTP status to return."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


@dataclass(frozen=True)
class PreparedImage:
    mime_type: str
    data: bytes


def sniff_mime(data: bytes) -> str | None:
    """Identify the format from file content. The filename extension is never trusted."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def prepare_image(data: bytes, max_bytes: int) -> PreparedImage:
    """Validate, orient, downscale, and re-encode an upload as JPEG.

    Re-encoding drops all metadata (including GPS). Orientation is applied first.
    """
    if len(data) > max_bytes:
        raise ImageRejectedError(413, f"Image is larger than {max_bytes} bytes")
    if sniff_mime(data) is None:
        raise ImageRejectedError(415, "Only JPEG, PNG and WEBP images are supported")
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            oriented = ImageOps.exif_transpose(image)
            oriented.thumbnail((MAX_SIDE_PX, MAX_SIDE_PX))
            rgb = oriented.convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise ImageRejectedError(422, "Image could not be decoded") from exc
    out = io.BytesIO()
    rgb.save(out, format="JPEG", quality=JPEG_QUALITY)
    return PreparedImage(mime_type="image/jpeg", data=out.getvalue())
