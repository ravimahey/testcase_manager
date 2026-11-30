"""Custom Django storage backend for Vercel Blob with local fallback."""

import json
import mimetypes
import urllib.error
import urllib.request
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class VercelBlobStorage(Storage):
    """Lightweight Vercel Blob storage backend using Python's standard library."""

    API_BASE = "https://blob.vercel-storage.com"

    def __init__(self, token=None, store_id=None):
        self.token = token or getattr(settings, "BLOB_READ_WRITE_TOKEN", "")
        self.store_id = store_id or getattr(settings, "BLOB_STORE_ID", "")

    def _headers(self, extra=None):
        headers = {
            "Authorization": f"Bearer {self.token}",
            "x-api-version": "7",
        }
        if extra:
            headers.update(extra)
        return headers

    def _save(self, name, content):
        clean_name = name.lstrip("/")
        data = content.read()
        content_type, _ = mimetypes.guess_type(clean_name)
        req = urllib.request.Request(
            f"{self.API_BASE}/{clean_name}",
            data=data,
            method="PUT",
            headers=self._headers({
                "x-content-type": content_type or "application/octet-stream",
                "x-add-random-suffix": "1",
            }),
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        return payload["url"]

    def _open(self, name, mode="rb"):
        target_url = self.url(name)
        with urllib.request.urlopen(target_url, timeout=30) as resp:
            return ContentFile(resp.read(), name=name)

    def exists(self, name):
        return False

    def url(self, name):
        if name.startswith("http://") or name.startswith("https://"):
            return name
        return f"https://{self.store_id}.public.blob.vercel-storage.com/{name.lstrip('/')}"

    def delete(self, name):
        if not name:
            return
        target_url = self.url(name)
        body = json.dumps({"urls": [target_url]}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.API_BASE}/delete",
            data=body,
            method="POST",
            headers=self._headers({"Content-Type": "application/json"}),
        )
        try:
            urllib.request.urlopen(req, timeout=15).close()
        except urllib.error.URLError:
            pass
