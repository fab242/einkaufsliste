"""Deterministische Produkterkennung mit expliziten Varianten.

Keine Ähnlichkeitssuche darf unterschiedliche Varianten stillschweigend gleichsetzen.
Der Katalog ist erweiterbar; EAN/Angebotszuordnung folgt separat.
"""
from dataclasses import dataclass
import re
import unicodedata


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    text = text.replace("ß", "ss")
    text = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


@dataclass(frozen=True)
class ProductVariant:
    id: str
    name: str
    category: str
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class MatchResult:
    status: str  # matched | ambiguous | unknown
    candidates: tuple[ProductVariant, ...]


class ProductCatalog:
    def __init__(self, variants: tuple[ProductVariant, ...]):
        ids = [item.id for item in variants]
        if len(ids) != len(set(ids)):
            raise ValueError("Produkt-IDs müssen eindeutig sein")
        self.variants = variants
        index: dict[str, list[ProductVariant]] = {}
        for item in variants:
            for value in (item.name, *item.aliases):
                key = normalize(value)
                if not key:
                    raise ValueError("Leerer Produktname/Alias")
                found = index.setdefault(key, [])
                if item not in found:
                    found.append(item)
        self.index = index

    def identify(self, query: str, preferred_id: str | None = None) -> MatchResult:
        """Nur eindeutige genaue Namen/Aliase automatisch zuordnen.

        Eine gespeicherte Präferenz löst ausschließlich Mehrdeutigkeit bei
        derselben Anfrage auf, niemals eine abweichende explizite Variante.
        """
        candidates = tuple(self.index.get(normalize(query), ()))
        if not candidates:
            return MatchResult("unknown", ())
        if len(candidates) == 1:
            return MatchResult("matched", candidates)
        if preferred_id:
            preferred = tuple(v for v in candidates if v.id == preferred_id)
            if preferred:
                return MatchResult("matched", preferred)
        return MatchResult("ambiguous", candidates)


DEFAULT_CATALOG = ProductCatalog((
    ProductVariant("chicken.raw.fillet", "Hähnchenbrustfilet", "Frischfleisch",
                   ("Hähnchenbrust zum Braten", "rohe Hähnchenbrust", "Hähnchenbrust")),
    ProductVariant("chicken.cold.cuts", "Hähnchenbrust-Aufschnitt", "Wurst & Aufschnitt",
                   ("Hähnchenbrust Wurst", "Hähnchenbrust in Scheiben", "Hähnchenbrust")),
    ProductVariant("cheese.gouda.block", "Gouda am Stück", "Käse",
                   ("Gouda Block", "Gouda", "Käse")),
    ProductVariant("cheese.gouda.slices", "Gouda in Scheiben", "Käse",
                   ("Gouda Scheiben", "Gouda", "Käse")),
    ProductVariant("tomato.fresh", "Frische Tomaten", "Gemüse", ("Tomaten frisch", "Tomaten")),
    ProductVariant("tomato.canned.chopped", "Gehackte Tomaten", "Konserven",
                   ("Tomaten gehackt", "Tomaten")),

    # Generic terms must not silently choose a specific size or product type.
    ProductVariant("bread.white.loaf", "Weißbrot", "Brot",
                   ("Weizenbrot", "Brot")),
    ProductVariant("bread.wholegrain.loaf", "Vollkornbrot", "Brot",
                   ("Brot Vollkorn", "Brot")),
    ProductVariant("bread.rye.loaf", "Roggenbrot", "Brot",
                   ("Brot Roggen", "Brot")),
    ProductVariant("eggs.six", "Eier (6er-Pack)", "Eier",
                   ("6 Eier", "Eier 6 Stück", "Eier")),
    ProductVariant("eggs.ten", "Eier (10er-Pack)", "Eier",
                   ("10 Eier", "Eier 10 Stück", "Eier")),
    ProductVariant("butter.unsalted", "Butter ungesalzen", "Butter",
                   ("Süßrahmbutter", "Butter natur", "Butter")),
    ProductVariant("butter.salted", "Butter gesalzen", "Butter",
                   ("Gesalzene Butter", "Butter mit Salz", "Butter")),
    ProductVariant("cheese.emmental.block", "Emmentaler am Stück", "Käse",
                   ("Emmentaler", "Käse")),
    ProductVariant("yogurt.natural", "Naturjoghurt", "Joghurt",
                   ("Joghurt natur", "Joghurt")),
    ProductVariant("yogurt.fruit", "Fruchtjoghurt", "Joghurt",
                   ("Joghurt mit Früchten", "Joghurt")),
    ProductVariant("apple.loose", "Äpfel lose", "Obst",
                   ("Lose Äpfel", "Äpfel")),
    ProductVariant("apple.packaged", "Äpfel abgepackt", "Obst",
                   ("Äpfel im Beutel", "Äpfel")),
    ProductVariant("onion.yellow", "Gelbe Zwiebeln", "Gemüse",
                   ("Speisezwiebeln", "Zwiebeln")),
    ProductVariant("onion.red", "Rote Zwiebeln", "Gemüse",
                   ("Rotzwiebeln", "Zwiebeln")),
    ProductVariant("coffee.ground", "Gemahlener Kaffee", "Kaffee",
                   ("Filterkaffee", "Kaffee gemahlen", "Kaffee")),
    ProductVariant("coffee.beans", "Kaffeebohnen", "Kaffee",
                   ("Ganze Kaffeebohnen", "Kaffee Bohnen", "Kaffee")),
    ProductVariant("coffee.instant", "Löslicher Kaffee", "Kaffee",
                   ("Instantkaffee", "Kaffee löslich", "Kaffee")),
    ProductVariant("coconut.milk.cooking", "Kokosmilch zum Kochen", "Konserven",
                   ("Kokosmilch Dose", "Kokosmilch")),
    ProductVariant("coconut.drink", "Kokosdrink", "Getränke",
                   ("Kokosmilch Getränk", "Kokosmilch")),
    ProductVariant("roll.wheat", "Weizenbrötchen", "Backwaren",
                   ("Helle Brötchen", "Brötchen")),
    ProductVariant("roll.wholegrain", "Vollkornbrötchen", "Backwaren",
                   ("Körnerbrötchen", "Brötchen")),
    ProductVariant("sausage.cold.cuts", "Wurstaufschnitt", "Wurst & Aufschnitt",
                   ("Aufschnitt Wurst", "Wurst")),
    ProductVariant("sausage.fresh", "Bratwurst", "Fleisch",
                   ("Frische Bratwurst", "Wurst")),
    ProductVariant("juice.apple", "Apfelsaft", "Getränke",
                   ("Saft Apfel", "Saft")),
    ProductVariant("juice.orange", "Orangensaft", "Getränke",
                   ("Saft Orange", "Saft")),
    ProductVariant("cleaner.kitchen.spray", "Küchenreiniger Spray", "Reinigung",
                   ("Küchenspray", "Küchenreiniger")),
    ProductVariant("cleaner.kitchen.refill", "Küchenreiniger Nachfüllpackung", "Reinigung",
                   ("Küchenreiniger Nachfüllbeutel", "Küchenreiniger")),
    ProductVariant("cleaner.bathroom.spray", "Badreiniger Spray", "Reinigung",
                   ("Badreiniger Sprühflasche", "Badreiniger", "Badreininger")),
    ProductVariant("cleaner.bathroom.refill", "Badreiniger Nachfüllpackung", "Reinigung",
                   ("Badreiniger Nachfüllbeutel", "Badreiniger", "Badreininger")),
    ProductVariant("bath.foam", "Schaumbad", "Körperpflege",
                   ("Badeschaum",)),
    ProductVariant("baking.paper.roll", "Backpapier Rolle", "Haushalt",
                   ("Backpapier auf Rolle", "Backpapier")),
    ProductVariant("baking.paper.sheets", "Backpapier Zuschnitte", "Haushalt",
                   ("Backpapier Blätter", "Backpapier")),
    ProductVariant("fish.fingers.frozen", "Fischstäbchen", "Tiefkühlprodukte",
                   ("TK Fischstäbchen", "Fischstäbchen tiefgekühlt")),
))
