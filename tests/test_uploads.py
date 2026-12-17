"""Uploads are checked, stored under random names and handed out only
as short-lived signed links."""
import io
import re

import pytest
from django.core import signing
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from core.files import SALT
from messaging.models import MessageAttachment
from tests.helpers import make_user

pytestmark = pytest.mark.django_db
PDF = b"%PDF-1.4\n%test\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


@pytest.fixture(autouse=True)
def _media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def _client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def _send(sender, recipient, *files):
    return _client(sender).post(
        "/api/v1/messaging/",
        {"subject": "Docs", "body": "See attached", "recipient": recipient.pk, "attachments": list(files)},
        format="multipart",
    )


def test_good_pdf_is_stored_under_a_random_name_and_linked_signed():
    a, b = make_user("presenter"), make_user("producer")
    r = _send(a, b, SimpleUploadedFile("contract.pdf", PDF, content_type="application/pdf"))
    assert r.status_code == 201, r.content
    att = MessageAttachment.objects.get()
    assert "contract" not in att.file.name and att.file.name.endswith(".pdf")
    link = r.json()["attachments"][0]["file"]
    assert "/api/v1/files/" in link and "/media/" not in link

    path = re.sub(r"^https?://[^/]+", "", link)
    got = APIClient().get(path)  # the signed link itself is the permission
    assert got.status_code == 200
    assert b"".join(got.streaming_content) == PDF
    assert got["X-Content-Type-Options"] == "nosniff"
    assert "sandbox" in got["Content-Security-Policy"]
    assert 'filename="contract.pdf"' in got["Content-Disposition"]


@pytest.mark.parametrize("name,content,why", [
    ("tool.exe", b"MZ\x90\x00", "type"),
    ("page.html", b"<html><script>alert(1)</script>", "type"),
    ("fake.pdf", b"<html><script>alert(1)</script>", "contents"),
    ("fake.png", b"%PDF-1.4", "contents"),
    ("empty.pdf", b"", "empty"),
])
def test_bad_uploads_are_refused_and_nothing_is_saved(name, content, why):
    a, b = make_user("presenter"), make_user("producer")
    r = _send(a, b, SimpleUploadedFile(name, content))
    assert r.status_code == 400, r.content
    assert why in r.json()["error"]["message"]
    assert not MessageAttachment.objects.exists()


def test_size_limit(settings):
    settings.MAX_UPLOAD_MB = 1
    a, b = make_user("presenter"), make_user("producer")
    big = PDF + b"0" * (1024 * 1024)
    r = _send(a, b, SimpleUploadedFile("big.pdf", big))
    assert r.status_code == 400 and "too large" in r.json()["error"]["message"]


def test_too_many_attachments():
    a, b = make_user("presenter"), make_user("producer")
    files = [SimpleUploadedFile(f"f{i}.pdf", PDF) for i in range(6)]
    assert _send(a, b, *files).status_code == 400


def test_expired_or_forged_links(settings):
    a, b = make_user("presenter"), make_user("producer")
    link = _send(a, b, SimpleUploadedFile("c.pdf", PDF)).json()["attachments"][0]["file"]
    path = re.sub(r"^https?://[^/]+", "", link)
    settings.FILE_LINK_MAX_AGE = -1
    assert APIClient().get(path).status_code == 404
    settings.FILE_LINK_MAX_AGE = 600
    forged = signing.dumps({"p": "../settings.py", "n": "x"}, salt="wrong-salt")
    assert APIClient().get(f"/api/v1/files/{forged}/").status_code == 404
    escape = signing.dumps({"p": "../etc/passwd", "n": "x"}, salt=SALT)
    assert APIClient().get(f"/api/v1/files/{escape}/").status_code == 404


def test_media_folder_is_not_served():
    a, b = make_user("presenter"), make_user("producer")
    _send(a, b, SimpleUploadedFile("c.pdf", PDF))
    name = MessageAttachment.objects.get().file.name
    assert APIClient().get(f"/media/{name}").status_code == 404


def test_outsider_never_gets_a_link():
    a, b, outsider = make_user("presenter"), make_user("producer"), make_user("reception")
    msg_id = _send(a, b, SimpleUploadedFile("c.pdf", PDF)).json()["id"]
    assert _client(outsider).get(f"/api/v1/messaging/{msg_id}/").status_code == 404
    inbox = _client(outsider).get("/api/v1/messaging/").json()
    assert "/api/v1/files/" not in str(inbox)
