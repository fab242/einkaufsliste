"""Persistente Auswahlpräferenzen ohne Speicherung privater Einkaufseinträge.

Die Speicherung erfolgt lokal in einer vom Aufrufer vorgegebenen JSON-Datei.
"""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from product_catalog import ProductCatalog, DEFAULT_CATALOG, normalize
from shopping_planner import choose_markets


class ShoppingPreferences:
    def __init__(self, path: str | Path, catalog: ProductCatalog = DEFAULT_CATALOG):
        self.path = Path(path)
        self.catalog = catalog
        self.markets: tuple[str, ...] = ()
        self.product_choices: dict[str, str] = {}
        if self.path.exists():
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            raw_markets = payload.get("markets", [])
            self.markets = choose_markets(raw_markets) if raw_markets else ()
            choices = payload.get("product_choices", {})
            if not isinstance(choices, dict):
                raise ValueError("Ungültige Präferenzen")
            self.product_choices = {
                normalize(key): value for key, value in choices.items()
                if isinstance(key, str) and isinstance(value, str)
            }

    def set_markets(self, markets: list[str]) -> None:
        self.markets = choose_markets(markets)
        self.save()

    def resolve(self, name: str):
        return self.catalog.identify(name, self.product_choices.get(normalize(name)))

    def learn(self, name: str, variant_id: str) -> None:
        candidates = self.catalog.identify(name).candidates
        if variant_id not in {v.id for v in candidates}:
            raise ValueError("Ausgewählte Variante passt nicht zum Produktnamen")
        self.product_choices[normalize(name)] = variant_id
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"markets": self.markets, "product_choices": self.product_choices}
        temp_name = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8",
                                    dir=self.path.parent, delete=False) as tmp:
                temp_name = tmp.name
                json.dump(payload, tmp, ensure_ascii=False, indent=2)
                tmp.flush()
                os.fsync(tmp.fileno())
            os.replace(temp_name, self.path)
        finally:
            if temp_name and os.path.exists(temp_name):
                os.unlink(temp_name)
