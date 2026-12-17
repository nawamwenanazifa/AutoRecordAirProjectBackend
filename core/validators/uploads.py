"""core/validators/uploads.py — what may be uploaded.

Every file the system accepts (receipts, proofs of airing, requisition
documents, purchase-order documents, message attachments, logos) is
checked here: a size limit, an allow-list of document and image types,
and the file's first bytes must match its extension, so a renamed
program or web page is refused.
"""
import os

from django.conf import settings
from django.core.exceptions import ValidationError

# extension -> accepted leading bytes ("magic numbers")
_ZIP = (b"PK\x03\x04",)               # .docx / .xlsx are zip packages
_OLE = (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",)  # old .doc / .xls
SIGNATURES = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".webp": (b"RIFF",),
    ".docx": _ZIP,
    ".xlsx": _ZIP,
    ".doc": _OLE,
    ".xls": _OLE,
    ".csv": None,   # plain text, checked below
    ".txt": None,
}
TEXT_EXTENSIONS = {".csv", ".txt"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def _max_bytes():
    return int(getattr(settings, "MAX_UPLOAD_MB", 10)) * 1024 * 1024


def _head(f, n=16):
    pos = f.tell() if hasattr(f, "tell") else 0
    try:
        f.seek(0)
        return f.read(n) or b""
    finally:
        f.seek(pos)


def validate_upload(f, *, allowed=None):
    """Raise ValidationError unless ``f`` is an acceptable upload."""
    if f is None:
        return
    name = getattr(f, "name", "") or ""
    ext = os.path.splitext(name)[1].lower()
    allowed = set(allowed or SIGNATURES)
    if ext not in allowed:
        kinds = ", ".join(sorted(e.lstrip(".").upper() for e in allowed))
        raise ValidationError(f"This type of file is not accepted. Use one of: {kinds}.", code="file_type")
    size = getattr(f, "size", None)
    if size is not None and size > _max_bytes():
        raise ValidationError(
            f"The file is too large. The limit is {getattr(settings, 'MAX_UPLOAD_MB', 10)} MB.", code="file_size",
        )
    if size == 0:
        raise ValidationError("The file is empty.", code="file_empty")
    head = _head(f)
    if ext in TEXT_EXTENSIONS:
        if b"\x00" in _head(f, 2048):
            raise ValidationError("The file does not look like text.", code="file_content")
        return
    sigs = SIGNATURES[ext]
    if not any(head.startswith(s) for s in sigs):
        raise ValidationError("The file's contents do not match its type.", code="file_content")
    if ext == ".webp" and head[8:12] != b"WEBP":
        raise ValidationError("The file's contents do not match its type.", code="file_content")


def validate_document_upload(f):
    validate_upload(f)


def validate_image_upload(f):
    validate_upload(f, allowed=IMAGE_EXTENSIONS)


def check_upload(f, *, image=False):
    """For views that take a file straight from request.FILES: validate
    and turn a refusal into the API's usual 400 error."""
    from core.exceptions import ValidationError as AppValidationError

    try:
        (validate_image_upload if image else validate_document_upload)(f)
    except ValidationError as exc:
        raise AppValidationError(message=exc.messages[0], code="FILE_REJECTED")
