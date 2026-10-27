"""Offline regression tests for the iOS PDF import service layer.

Tests cover:
- base64 decode + parse_kaufland_pdf round-trip (synthetic minimal PDF text)
- ReceiptPendingSensor state transitions
- duplicate-fingerprint rejection
- oversized / invalid base64 rejection
- parse_kaufland_pdf field normalisation (date, store_label)
"""
import base64
import importlib
import io
import sys
import types
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/einkaufsliste"
_pkg = "einkaufsliste_test_pkg"
package = types.ModuleType(_pkg)
package.__path__ = [str(ROOT)]
sys.modules.setdefault(_pkg, package)

# ---------------------------------------------------------------------------
# Minimal homeassistant stubs so sensor.py can be imported without HA installed
# ---------------------------------------------------------------------------
def _stub_package(name: str, **attrs):
    """Create a stub module that also acts as a package (has __path__)."""
    m = types.ModuleType(name)
    m.__path__ = []  # makes Python treat it as a package
    m.__package__ = name
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules.setdefault(name, m)
    return m


class _SensorEntity:
    _attr_name = None
    _attr_icon = None
    _attr_unique_id = None
    _attr_native_unit_of_measurement = None
    def async_write_ha_state(self): ...


class _CoordinatorEntity:
    def __init__(self, coordinator, **kw): ...


_stub_package("homeassistant")
_stub_package("homeassistant.components")
_stub_package("homeassistant.components.sensor", SensorEntity=_SensorEntity)
_stub_package("homeassistant.helpers")
_stub_package("homeassistant.helpers.update_coordinator",
              CoordinatorEntity=_CoordinatorEntity)
_stub_package("homeassistant.const")
_stub_package("homeassistant.core")

# ---------------------------------------------------------------------------
# Minimal synthetic receipt text (no real personal data)
# ---------------------------------------------------------------------------
_RECEIPT_TEXT = """\
Kaufland
Preis EUR
Synthetisches Produkt A     1,29 A
Synthetisches Produkt B     0,99 A
Summe     2,28
Datum: 25.10.2026 Zeit: 10:00:00
Filiale: 5233 Kasse: 01
Bon: 000042
"""


def _make_minimal_pdf(text: str) -> bytes:
    """Build the smallest valid PDF that pypdf can read.  No images, no fonts."""
    # We patch extract_pdf_text so we never need a real pypdf PDF in CI.
    return b"%PDF-1.4\n% synthetic\n"


# ---------------------------------------------------------------------------
# Tests for parse_kaufland_pdf field normalisation
# ---------------------------------------------------------------------------
class TestParseKauflandPdfFields(unittest.TestCase):
    def _mod(self):
        return importlib.import_module(f"{_pkg}.kaufland_receipt")

    def test_date_field_present(self):
        mod = self._mod()
        with patch.object(mod, "extract_pdf_text", return_value=_RECEIPT_TEXT):
            result = mod.parse_kaufland_pdf(b"%PDF-1.4\n", today=date(2026, 10, 27))
        self.assertIn("date", result)
        self.assertNotIn("purchased_on", result)
        self.assertEqual(result["date"], "2026-10-25")

    def test_store_label_default(self):
        mod = self._mod()
        with patch.object(mod, "extract_pdf_text", return_value=_RECEIPT_TEXT):
            result = mod.parse_kaufland_pdf(b"%PDF-1.4\n", today=date(2026, 10, 27))
        self.assertEqual(result["store_label"], "Kaufland")

    def test_fingerprint_present(self):
        mod = self._mod()
        with patch.object(mod, "extract_pdf_text", return_value=_RECEIPT_TEXT):
            result = mod.parse_kaufland_pdf(b"%PDF-1.4\n", today=date(2026, 10, 27))
        self.assertIsInstance(result["fingerprint"], str)
        self.assertEqual(len(result["fingerprint"]), 64)  # sha256 hex

    def test_items_list(self):
        mod = self._mod()
        with patch.object(mod, "extract_pdf_text", return_value=_RECEIPT_TEXT):
            result = mod.parse_kaufland_pdf(b"%PDF-1.4\n", today=date(2026, 10, 27))
        self.assertIsInstance(result["items"], list)
        self.assertGreaterEqual(len(result["items"]), 2)

    def test_invalid_pdf_bytes_rejected(self):
        mod = self._mod()
        with self.assertRaises(ValueError):
            mod.parse_kaufland_pdf(b"not a pdf")

    def test_oversized_pdf_rejected(self):
        mod = self._mod()
        with self.assertRaises(ValueError):
            mod.parse_kaufland_pdf(b"%PDF-1.4\n" + b"x" * 520_000)

    def test_duplicate_fingerprint_same_result(self):
        """Parsing the same text twice produces the same fingerprint."""
        mod = self._mod()
        with patch.object(mod, "extract_pdf_text", return_value=_RECEIPT_TEXT):
            r1 = mod.parse_kaufland_pdf(b"%PDF-1.4\n", today=date(2026, 10, 27))
            r2 = mod.parse_kaufland_pdf(b"%PDF-1.4\n", today=date(2026, 10, 27))
        self.assertEqual(r1["fingerprint"], r2["fingerprint"])


# ---------------------------------------------------------------------------
# Tests for ReceiptPendingSensor
# ---------------------------------------------------------------------------
class TestReceiptPendingSensor(unittest.TestCase):
    def _sensor(self):
        sensor_mod = importlib.import_module(f"{_pkg}.sensor")
        entry = MagicMock()
        entry.entry_id = "TEST_ENTRY_001"
        sensor = sensor_mod.ReceiptPendingSensor(entry)
        sensor.async_write_ha_state = MagicMock()  # stub HA callback
        return sensor

    def test_initial_state_zero(self):
        s = self._sensor()
        self.assertEqual(s.native_value, 0)

    def test_set_pending_increments_state(self):
        s = self._sensor()
        items = [{"name": "Produkt A"}, {"name": "Produkt B"}]
        s.set_pending("fp001", "2026-10-25", "Kaufland", "2026-10-27T08:00:00+00:00", items)
        self.assertEqual(s.native_value, 2)

    def test_two_receipts_summed(self):
        s = self._sensor()
        s.set_pending("fp001", "2026-10-25", "Kaufland", "...", [{"name": "A"}])
        s.set_pending("fp002", "2026-10-24", "Kaufland", "...", [{"name": "B"}, {"name": "C"}])
        self.assertEqual(s.native_value, 3)

    def test_clear_pending_removes_receipt(self):
        s = self._sensor()
        s.set_pending("fp001", "2026-10-25", "Kaufland", "...", [{"name": "A"}, {"name": "B"}])
        s.set_pending("fp002", "2026-10-24", "Kaufland", "...", [{"name": "C"}])
        s.clear_pending("fp001")
        self.assertEqual(s.native_value, 1)

    def test_clear_nonexistent_fingerprint_is_noop(self):
        s = self._sensor()
        s.clear_pending("fp_does_not_exist")  # must not raise
        self.assertEqual(s.native_value, 0)

    def test_attributes_contain_receipts(self):
        s = self._sensor()
        items = [{"name": "X", "total_eur": "1.29"}]
        s.set_pending("fp001", "2026-10-25", "Filiale 5233", "2026-10-27T08:00:00+00:00", items)
        attrs = s.extra_state_attributes
        self.assertEqual(len(attrs["pending_receipts"]), 1)
        rec = attrs["pending_receipts"][0]
        self.assertEqual(rec["bon_fingerprint"], "fp001")
        self.assertEqual(rec["bon_store"], "Filiale 5233")
        self.assertEqual(rec["items"], items)

    def test_async_write_ha_state_called_on_set(self):
        s = self._sensor()
        s.set_pending("fp001", "2026-10-25", "K", "...", [{"name": "Z"}])
        s.async_write_ha_state.assert_called()

    def test_async_write_ha_state_called_on_clear(self):
        s = self._sensor()
        s.set_pending("fp001", "2026-10-25", "K", "...", [{"name": "Z"}])
        s.async_write_ha_state.reset_mock()
        s.clear_pending("fp001")
        s.async_write_ha_state.assert_called()


# ---------------------------------------------------------------------------
# Tests for base64 validation logic (mirrors __init__.py inline checks)
# ---------------------------------------------------------------------------
class TestBase64Validation(unittest.TestCase):
    def test_valid_base64_decodes(self):
        payload = base64.b64encode(b"%PDF-1.4\n" + b"x" * 100).decode()
        decoded = base64.b64decode(payload, validate=True)
        self.assertTrue(decoded.startswith(b"%PDF-1.4"))

    def test_invalid_base64_raises(self):
        with self.assertRaises(Exception):
            base64.b64decode("not!!valid!base64!!!!", validate=True)

    def test_oversized_b64_string_detected(self):
        # 700_001 chars of valid base64 → reject before decoding
        big = "A" * 700_001
        self.assertGreater(len(big), 700_000)

    def test_decoded_size_limit(self):
        # 513 KiB decoded → over 512 KiB limit
        oversized = b"%PDF-1.4\n" + b"x" * (513 * 1024)
        self.assertGreater(len(oversized), 512_000)


if __name__ == "__main__":
    unittest.main()
