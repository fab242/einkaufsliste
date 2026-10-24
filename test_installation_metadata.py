"""Repository installation metadata checks, independent of Home Assistant."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
INTEGRATION = ROOT / "custom_components" / "einkaufsliste"


class InstallationMetadataTests(unittest.TestCase):
    def test_hacs_metadata_present(self):
        hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
        self.assertTrue(hacs["name"])
        self.assertTrue(hacs["homeassistant"])
        self.assertTrue(INTEGRATION.is_dir())

    def test_integration_files_present(self):
        manifest = json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["domain"], "einkaufsliste")
        self.assertTrue(manifest["config_flow"])
        for path in ("__init__.py", "config_flow.py", "coordinator.py",
                     "sensor.py", "dm_mcp.py", "open_prices.py"):
            with self.subTest(path=path):
                self.assertTrue((INTEGRATION / path).is_file())


if __name__ == "__main__":
    unittest.main()
