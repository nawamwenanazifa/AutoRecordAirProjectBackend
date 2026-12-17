"""core/files.py — storing uploads and handing them out safely.

Storage: every upload is saved under a random name (the original name
is kept only for display), so paths cannot be guessed or collide.

Downloads: uploads are never served straight from the media folder.
The API gives out short-lived signed links instead
(``/api/v1/files/<token>/``). A link is created only when a serializer
shows the record to someone allowed to see it, names one file, and
expires after ``FILE_LINK_MAX_AGE`` seconds (10 minutes by default).
Files are sent as downloads with ``nosniff`` and a sandbox policy, so a
file can never run as a page on the app's own address.
"""
import mimetypes
import os
import uuid

from django.conf import settings
from django.core import signing
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404, HttpResponseNotAllowed
from django.urls import reverse
from django.utils import timezone
from django.utils.deconstruct import deconstructible
from rest_framework import serializers

SALT = "core.files.download"
INLINE_TYPES = {"application/pdf", "image/png", "image/jpeg", "image/webp"}


@deconstructible
class RandomUploadPath:
    """``upload_to`` that keeps the folder and extension, randomises the name."""

    def __init__(self, folder):
        self.folder = folder.rstrip("/")

    def __call__(self, instance, filename):
        ext = os.path.splitext(filename)[1].lower()[:10]
        return f"{timezone.now():{self.folder}}/{uuid.uuid4().hex}{ext}"

    def __eq__(self, other):
        return isinstance(other, RandomUploadPath) and other.folder == self.folder


def _max_age():
    return int(getattr(settings, "FILE_LINK_MAX_AGE", 600))


def signed_file_url(fieldfile, request=None, *, filename=None):
    """A short-lived download link for one stored file, or None."""
    if not fieldfile:
        return None
    token = signing.dumps({"p": fieldfile.name, "n": filename or os.path.basename(fieldfile.name)}, salt=SALT)
    path = reverse("protected-file", args=[token])
    return request.build_absolute_uri(path) if request else path


def serve_protected_file(request, token):
    if request.method not in ("GET", "HEAD"):
        return HttpResponseNotAllowed(["GET", "HEAD"])
    try:
        data = signing.loads(token, salt=SALT, max_age=_max_age())
    except signing.BadSignature:
        raise Http404("This link has expired. Open the record again to get a new one.")
    name = data.get("p") or ""
    if not name or ".." in name.split("/") or name.startswith("/") or not default_storage.exists(name):
        raise Http404()
    download_name = data.get("n") or os.path.basename(name)
    content_type = mimetypes.guess_type(download_name)[0] or "application/octet-stream"
    inline = content_type in INLINE_TYPES and request.GET.get("download") != "1"
    response = FileResponse(
        default_storage.open(name, "rb"), as_attachment=not inline, filename=download_name,
        content_type=content_type,
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox; default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"
    response["Cache-Control"] = "private, no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response


class ProtectedFileField(serializers.FileField):
    """Accepts uploads like FileField; shows a signed, expiring link
    instead of the storage URL."""

    def to_representation(self, value):
        if not value:
            return None
        return signed_file_url(value, self.context.get("request"))


class ProtectedImageField(serializers.ImageField):
    def to_representation(self, value):
        if not value:
            return None
        return signed_file_url(value, self.context.get("request"))
