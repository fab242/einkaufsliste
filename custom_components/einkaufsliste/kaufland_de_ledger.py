"""Local-only SQLite receipt ledger: atomic de-duplication and price recording.

No connection to Kaufland, Home Assistant, OAuth, network, or background jobs.
Callers own the SQLite connection and its secure file location and permissions.
"""
from __future__ import annotations

import sqlite3

from .kaufland_de_offline import parse_synthetic


def initialize_ledger(conn: sqlite3.Connection) -> None:
    """Create an offline-only schema; caller must protect its private DB file."""
    if conn.in_transaction:
        raise ValueError("Initialize outside an active transaction")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS receipt_keys (
            key TEXT PRIMARY KEY CHECK(length(key) = 64)
        );
        CREATE TABLE IF NOT EXISTS verified_receipt_prices (
            receipt_key TEXT NOT NULL REFERENCES receipt_keys(key),
            line_index INTEGER NOT NULL,
            variant_id TEXT NOT NULL,
            ean TEXT NOT NULL,
            pack_quantity INTEGER NOT NULL,
            pack_unit TEXT NOT NULL,
            unit_price_cents INTEGER NOT NULL CHECK(unit_price_cents > 0),
            purchase_date TEXT NOT NULL,
            PRIMARY KEY (receipt_key, line_index)
        );
    """)


def commit_verified_receipt(conn: sqlite3.Connection, receipt: dict, *,
                            secret: bytes, verified_products: dict) -> bool:
    """Persist a wholly verified synthetic receipt exactly once.

    Returns False for a previously committed receipt. The idempotency record
    and all price rows commit in one SQLite transaction; on any failure they
    roll back together. This never writes to Home Assistant's price store.
    """
    previews, _ = parse_synthetic({"transactions": [receipt]}, secret=secret,
                                  verified_products=verified_products)
    if len(previews) != 1:
        raise ValueError("Expected one receipt")
    preview = previews[0]
    if not preview["items"] or not all(
            p["eligible_for_automatic_price"] for p in preview["items"]):
        raise ValueError("Receipt needs independently verified item and pack details")
    if conn.in_transaction:
        raise ValueError("Caller transaction is already active")
    key = preview["duplicate_key"]
    conn.execute("BEGIN IMMEDIATE")
    try:
        if conn.execute("SELECT 1 FROM receipt_keys WHERE key = ?", (key,)).fetchone():
            conn.rollback()
            return False
        conn.execute("INSERT INTO receipt_keys(key) VALUES (?)", (key,))
        for index, item in enumerate(preview["items"]):
            product = verified_products[item["ean"]]
            conn.execute(
                """INSERT INTO verified_receipt_prices
                   (receipt_key, line_index, variant_id, ean, pack_quantity,
                    pack_unit, unit_price_cents, purchase_date)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (key, index, item["verified_variant_id"], item["ean"],
                 product["pack_quantity"], product["pack_unit"],
                 item["unit_price_cents"], preview["purchase_date"]),
            )
        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
