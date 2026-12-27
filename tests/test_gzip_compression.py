"""Native FastAPI responses are gzip-compressed when the client asks (THU-477)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from fastapi.testclient import TestClient

from backend.main import app


class GzipTest(unittest.TestCase):
    def test_large_native_response_is_gzipped(self):
        client = TestClient(app)
        r = client.get('/openapi.json', headers={'Accept-Encoding': 'gzip'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get('content-encoding'), 'gzip')
        self.assertIn('paths', r.json())  # httpx decodes transparently

    def test_not_gzipped_without_accept_encoding(self):
        client = TestClient(app)
        r = client.get('/openapi.json', headers={'Accept-Encoding': 'identity'})
        self.assertIsNone(r.headers.get('content-encoding'))


if __name__ == '__main__':
    unittest.main()
