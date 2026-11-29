"""BOM regression using isolated fixtures, no private home reads."""
import json
import os
from pathlib import Path
import tempfile
import unittest

_home = tempfile.TemporaryDirectory(prefix="bmo-bom-test-")
os.environ["BMO_HOME"] = _home.name
from bmo_backend import logger, safe_read_text

class BomRegression(unittest.TestCase):
    def test_bom_json(self):
        path = Path(_home.name) / "bom.json"
        path.write_bytes(b'\xef\xbb\xbf{"test": true}')
        self.assertEqual(json.loads(safe_read_text(path, "{}")), {"test": True})

    def test_missing_file(self):
        self.assertEqual(safe_read_text(Path(_home.name) / "missing", "{}"), "{}")

def tearDownModule():
    for handler in logger.handlers[:]:
        if getattr(handler, "baseFilename", None) == str(Path(_home.name) / "logs" / "bmo.log"):
            logger.removeHandler(handler)
            handler.close()
    _home.cleanup()


if __name__ == "__main__":
    unittest.main()
