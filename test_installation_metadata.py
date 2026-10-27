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

    def test_pdf_dependency_declared(self):
        # kaufland_receipt.py imports pypdf; Home Assistant only installs
        # packages listed in the manifest. Keep the pin aligned with CI.
        manifest = json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))
        receipt = (INTEGRATION / "kaufland_receipt.py").read_text(encoding="utf-8")
        workflow = (ROOT / ".github" / "workflows" / "ha-validation.yml").read_text(encoding="utf-8")
        self.assertIn("from pypdf import", receipt)
        pins = [r for r in manifest["requirements"] if r.startswith("pypdf==")]
        self.assertEqual(len(pins), 1)
        self.assertIn(pins[0], workflow)


if __name__ == "__main__":
    unittest.main()
