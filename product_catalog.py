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
                   ("Gouda Block", "Gouda")),
    ProductVariant("cheese.gouda.slices", "Gouda in Scheiben", "Käse",
                   ("Gouda Scheiben", "Gouda")),
    ProductVariant("tomato.fresh", "Frische Tomaten", "Gemüse", ("Tomaten frisch", "Tomaten")),
    ProductVariant("tomato.canned.chopped", "Gehackte Tomaten", "Konserven",
                   ("Tomaten gehackt", "Tomaten")),
))
