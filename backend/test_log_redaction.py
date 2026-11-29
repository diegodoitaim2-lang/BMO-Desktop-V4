"""O arquivo de log nunca pode guardar chaves de API em texto puro."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
_temp = tempfile.TemporaryDirectory(prefix="bmo-log-redaction-")
os.environ["BMO_HOME"] = _temp.name
sys.path.insert(0, str(ROOT / "backend"))
import bmo_backend  # noqa: E402
from backend.security import register_secrets  # noqa: E402

SECRET = "sk-or-v1-0123456789abcdef0123456789abcdef"


class LogRedaction(unittest.TestCase):
    def test_registered_secret_and_url_key_are_hidden(self):
        register_secrets([SECRET])
        bmo_backend.log_event("provider_test_failed", error=f"401 for key {SECRET}",
                              url="https://api.example.com/v1?api_key=abcdef1234567890")
        for handler in bmo_backend.logger.handlers:
            handler.flush()
        text = (bmo_backend.LOG_DIR / "bmo.log").read_text(encoding="utf-8")
        self.assertIn("provider_test_failed", text)
        self.assertNotIn(SECRET, text)
        self.assertNotIn("abcdef1234567890", text)
        self.assertIn("[credencial protegida]", text)


if __name__ == "__main__":
    unittest.main()
