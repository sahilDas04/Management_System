import csv
import io
import re
import warnings

from fastapi import Response, UploadFile
from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from ..core.errors import invalid
from .models import StoredFile

MAX_PHOTO = 5 * 1024 * 1024
MAX_DOCUMENT = 5 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 40_000_000

DOCUMENT_TYPES = {
    ".pdf": ("application/pdf", b"%PDF-"),
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", b"PK"),
}


def read_limited(upload: UploadFile, limit: int, field: str) -> bytes:
    data = upload.file.read(limit + 1)
    if len(data) > limit:
        raise invalid(**{field: f"The file must be {limit // (1024 * 1024)} MB or smaller."})
    if not data:
        raise invalid(**{field: "The file is empty."})
    return data


def store_photo(db: Session, upload: UploadFile) -> StoredFile:
    """Decode and re-encode, which drops location metadata and anything hidden in the file."""
    data = read_limited(upload, MAX_PHOTO, "photo")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"])
            image = ImageOps.exif_transpose(image).convert("RGB")
            image = ImageOps.fit(image, (400, 400))
    except Exception as error:
        raise invalid(photo="Upload a JPG, PNG or WebP image.") from error
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return _save(db, "photo.jpg", "image/jpeg", out.getvalue())


def store_document(db: Session, upload: UploadFile, field: str = "file") -> StoredFile:
    data = read_limited(upload, MAX_DOCUMENT, field)
    name = re.sub(r"[^\w.\- ]", "_", (upload.filename or "file").replace("\\", "/").split("/")[-1])
    suffix = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    kind = DOCUMENT_TYPES.get(suffix)
    if not kind or not data.startswith(kind[1]):
        raise invalid(**{field: "Upload a PDF, Word (.docx), JPG or PNG file."})
    return _save(db, name[-150:], kind[0], data)


def _save(db: Session, name: str, content_type: str, data: bytes) -> StoredFile:
    stored = StoredFile(filename=name, content_type=content_type, size=len(data), data=data)
    db.add(stored)
    db.flush()
    return stored


def remove_file(db: Session, file_id: int | None) -> None:
    if file_id and (stored := db.get(StoredFile, file_id)):
        db.delete(stored)


def send_file(stored: StoredFile, inline: bool = False) -> Response:
    disposition = "inline" if inline else "attachment"
    ascii_name = stored.filename.encode("ascii", "replace").decode().replace("?", "_")
    return Response(
        stored.data,
        media_type=stored.content_type,
        headers={
            "Content-Disposition": f'{disposition}; filename="{ascii_name}"',
            "Cache-Control": "private, max-age=300",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )


def _safe_cell(value) -> str:
    """Stop spreadsheet programs from running text that looks like a formula."""
    text = "" if value is None else str(value)
    if isinstance(value, str) and text[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def csv_response(filename: str, header: list[str], rows) -> Response:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    writer.writerows([_safe_cell(v) for v in row] for row in rows)
    return Response(
        "\ufeff" + out.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
