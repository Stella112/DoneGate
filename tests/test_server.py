import unittest

from donegate.server import _safe_display_url


class ServerTests(unittest.TestCase):
    def test_display_url_does_not_expose_credentials(self):
        self.assertEqual(_safe_display_url("https://user:secret@example.test:8443/ollama"), "https://example.test:8443")

    def test_empty_display_url_is_empty(self):
        self.assertEqual(_safe_display_url(""), "")


if __name__ == "__main__":
    unittest.main()
