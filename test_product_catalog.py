import unittest

from product_catalog import DEFAULT_CATALOG, ProductCatalog, ProductVariant


class VariantMatchingTests(unittest.TestCase):
    def test_explicit_fillet(self):
        result = DEFAULT_CATALOG.identify("Hähnchenbrustfilet")
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.candidates[0].id, "chicken.raw.fillet")

    def test_explicit_cold_cuts(self):
        result = DEFAULT_CATALOG.identify("Hähnchenbrust-Aufschnitt")
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.candidates[0].id, "chicken.cold.cuts")

    def test_ambiguous_name_requires_decision(self):
        result = DEFAULT_CATALOG.identify("Hähnchenbrust")
        self.assertEqual(result.status, "ambiguous")
        self.assertEqual(len(result.candidates), 2)

    def test_preference_only_resolves_ambiguity(self):
        result = DEFAULT_CATALOG.identify("Hähnchenbrust", "chicken.cold.cuts")
        self.assertEqual(result.candidates[0].id, "chicken.cold.cuts")
        result = DEFAULT_CATALOG.identify("Hähnchenbrustfilet", "chicken.cold.cuts")
        self.assertEqual(result.candidates[0].id, "chicken.raw.fillet")

    def test_unknown_does_not_guess(self):
        self.assertEqual(DEFAULT_CATALOG.identify("Hähnchenbrust paniert").status, "unknown")

    def test_other_generic_variants(self):
        self.assertEqual(DEFAULT_CATALOG.identify("Gouda").status, "ambiguous")
        self.assertEqual(DEFAULT_CATALOG.identify("Tomaten").status, "ambiguous")
        self.assertEqual(DEFAULT_CATALOG.identify("Gouda in Scheiben").candidates[0].id,
                         "cheese.gouda.slices")

    def test_case_and_punctuation(self):
        self.assertEqual(DEFAULT_CATALOG.identify("  HÄHNCHENBRUST - AUFSCHNITT ").status,
                         "matched")

    def test_duplicate_ids_rejected(self):
        item = ProductVariant("duplicate", "a", "b", ())
        with self.assertRaises(ValueError):
            ProductCatalog((item, item))


if __name__ == "__main__":
    unittest.main()
