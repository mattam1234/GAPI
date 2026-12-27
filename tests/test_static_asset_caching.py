"""Static assets: versioned URLs, long cache only when versioned, deferred scripts (THU-477)."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from fastapi.testclient import TestClient

from backend.main import app


class StaticAssetCachingTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_index_uses_versioned_deferred_scripts(self):
        html = self.client.get('/').text
        scripts = re.findall(r'<script[^>]*src="([^"]+)"', html)
        self.assertTrue(scripts)
        for tag in re.findall(r'<script[^>]*src="[^"]+"[^>]*>', html):
            self.assertIn(' defer', tag)
        for src in scripts:
            self.assertRegex(src, r'^/static/[\w.-]+\?v=\d+$')
        self.assertRegex(html, r'href="/static/style\.css\?v=\d+"')

    def test_versioned_static_cached_for_a_year(self):
        r = self.client.get('/static/main.js?v=1')
        self.assertEqual(r.status_code, 200)
        self.assertIn('max-age=31536000', r.headers.get('cache-control', ''))

    def test_unversioned_static_not_long_cached(self):
        r = self.client.get('/static/main.js')
        self.assertEqual(r.status_code, 200)
        self.assertNotIn('max-age=31536000', r.headers.get('cache-control', ''))


if __name__ == '__main__':
    unittest.main()
