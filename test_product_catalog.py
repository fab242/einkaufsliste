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

    def test_common_terms_have_explicit_candidates(self):
        names = ("Brot", "Eier", "Butter", "Käse", "Joghurt", "Äpfel",
                 "Tomaten", "Zwiebeln", "Kaffee", "Kokosmilch", "Brötchen",
                 "Wurst", "Saft", "Küchenreiniger", "Badreininger",
                 "Schaumbad", "Backpapier", "Fischstäbchen")
        for name in names:
            with self.subTest(name=name):
                result = DEFAULT_CATALOG.identify(name)
                self.assertIn(result.status, ("matched", "ambiguous"))
                self.assertTrue(result.candidates)

    def test_generic_names_never_guess_specific_variant(self):
        for name in ("Brot", "Eier", "Butter", "Käse", "Joghurt",
                     "Kokosmilch", "Kaffee", "Wurst", "Saft", "Backpapier"):
            with self.subTest(name=name):
                self.assertEqual(DEFAULT_CATALOG.identify(name).status, "ambiguous")

    def test_synonyms_typo_and_explicit_preferences(self):
        self.assertEqual(DEFAULT_CATALOG.identify("Weizenbrot").candidates[0].id,
                         "bread.white.loaf")
        self.assertEqual(DEFAULT_CATALOG.identify("Eier 10 Stück").candidates[0].id,
                         "eggs.ten")
        self.assertEqual(DEFAULT_CATALOG.identify("Badreiniger").status, "ambiguous")
        self.assertEqual(DEFAULT_CATALOG.identify("Badreininger").status, "ambiguous")
        self.assertEqual(DEFAULT_CATALOG.identify("Fischstäbchen").status, "matched")
        self.assertEqual(DEFAULT_CATALOG.identify("Kaffee", "coffee.beans").candidates[0].id,
                         "coffee.beans")
        self.assertEqual(DEFAULT_CATALOG.identify("Gemahlener Kaffee",
                         "coffee.beans").candidates[0].id, "coffee.ground")

    def test_both_catalog_files_stay_identical(self):
        from pathlib import Path
        root = Path(__file__).resolve().parent
        self.assertEqual((root / "product_catalog.py").read_bytes(),
                         (root / "custom_components" / "einkaufsliste" /
                          "product_catalog.py").read_bytes())


if __name__ == "__main__":
    unittest.main()
