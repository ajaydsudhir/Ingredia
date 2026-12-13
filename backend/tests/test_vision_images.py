import io

import pytest
from PIL import Image

from ingredia.vision.images import ImageRejectedError, prepare_image, sniff_mime


def _png_bytes(size: tuple[int, int] = (64, 48)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color=(200, 30, 30)).save(buffer, format="PNG")
    return buffer.getvalue()


def test_sniff_detects_formats_by_content() -> None:
    assert sniff_mime(_png_bytes()) == "image/png"
    assert sniff_mime(b"\xff\xd8\xff\xe0rest") == "image/jpeg"
    assert sniff_mime(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"
    assert sniff_mime(b"plain text") is None


def test_spoofed_extension_is_rejected() -> None:
    with pytest.raises(ImageRejectedError) as exc:
        prepare_image(b"<html>not an image</html>", max_bytes=1_000_000)
    assert exc.value.status_code == 415


def test_oversize_upload_is_rejected() -> None:
    with pytest.raises(ImageRejectedError) as exc:
        prepare_image(_png_bytes(), max_bytes=10)
    assert exc.value.status_code == 413


def test_corrupt_image_is_rejected_as_undecodable() -> None:
    truncated = _png_bytes()[:40]
    with pytest.raises(ImageRejectedError) as exc:
        prepare_image(truncated, max_bytes=1_000_000)
    assert exc.value.status_code == 422


def test_output_is_jpeg_downscaled_and_metadata_free() -> None:
    buffer = io.BytesIO()
    source = Image.new("RGB", (2000, 1000), color=(10, 200, 10))
    exif = Image.Exif()
    exif[0x8825] = {1: "N"}  # GPS IFD: should not survive re-encoding
    source.save(buffer, format="JPEG", exif=exif)

    prepared = prepare_image(buffer.getvalue(), max_bytes=10_000_000)

    assert prepared.mime_type == "image/jpeg"
    with Image.open(io.BytesIO(prepared.data)) as result:
        assert result.format == "JPEG"
        assert max(result.size) == 1024
        assert not result.getexif()
