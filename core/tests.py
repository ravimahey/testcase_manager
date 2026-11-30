"""Tests for health check and VercelBlobStorage backend."""

import json
from io import BytesIO
from unittest.mock import MagicMock, patch
from django.core.files.base import ContentFile
from django.test import SimpleTestCase
from core.storage import VercelBlobStorage


class VercelBlobStorageTests(SimpleTestCase):
    def test_save_and_url_with_mocked_vercel_api(self):
        storage = VercelBlobStorage(token="test_token", store_id="store_123")
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({
            "url": "https://store_123.public.blob.vercel-storage.com/attachments/test-abc.png"
        }).encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp

        with patch("urllib.request.urlopen", return_value=mock_resp) as mock_urlopen:
            saved_name = storage._save("attachments/test.png", ContentFile(b"pngbytes"))
            self.assertEqual(
                saved_name,
                "https://store_123.public.blob.vercel-storage.com/attachments/test-abc.png",
            )
            self.assertEqual(storage.url(saved_name), saved_name)
            req = mock_urlopen.call_args[0][0]
            self.assertEqual(req.get_method(), "PUT")
            self.assertEqual(req.headers["Authorization"], "Bearer test_token")
