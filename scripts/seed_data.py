"""Validate the competition dataset and load the catalogue into PostgreSQL."""

import json
from collections import Counter
from pathlib import Path

from sqlalchemy import Connection, Table
from sqlalchemy.dialects.postgresql import insert

from twiggy.db import get_engine
from twiggy.models import Dish, Restaurant

DATASET = (
    Path(__file__).resolve().parents[1]
    / "1797832421911-twiggy_genie_v1"
    / "twiggy_genie_v1"
)


def read_rows(name: str, expected_ids: set, fields: set[str]) -> list[dict]:
    rows = json.loads((DATASET / f"{name}.json").read_text(encoding="utf-8"))
    for row in rows:
        missing = {field for field in fields if row.get(field) is None}
        if missing:
            raise ValueError(f"{name} {row.get('id')}: missing {sorted(missing)}")
    if len(rows) != len(expected_ids) or {row["id"] for row in rows} != expected_ids:
        raise ValueError(f"{name}: expected {len(expected_ids)} unique dataset IDs")
    return rows


def load_intents() -> list[dict]:
    return read_rows("intents", set(range(1, 41)), {"id", "profile", "text", "expect"})


def load_catalogue() -> tuple[list[dict], list[dict]]:
    restaurants = read_rows(
        "restaurants",
        {f"R{i:03}" for i in range(1, 121)},
        set(Restaurant.__table__.columns.keys()),
    )
    dishes = read_rows(
        "dishes",
        {f"D{i:04}" for i in range(1, 3001)},
        set(Dish.__table__.columns.keys()),
    )
    counts = Counter(dish["restaurant_id"] for dish in dishes)
    for restaurant in restaurants:
        if counts[restaurant["id"]] != 25:
            raise ValueError(f"{restaurant['id']}: expected 25 dishes")
    for dish in dishes:
        allergens = dish["allergens"]
        if not isinstance(allergens, list) or not all(
            isinstance(item, str) and item.strip() for item in allergens
        ):
            raise ValueError(f"{dish['id']}: invalid allergens")
        dish["allergens"] = [item.strip().lower() for item in allergens]
    return restaurants, dishes


def upsert(connection: Connection, table: Table, rows: list[dict]) -> None:
    statement = insert(table)
    updates = {
        col.name: statement.excluded[col.name] for col in table.c if not col.primary_key
    }
    connection.execute(
        statement.on_conflict_do_update(index_elements=["id"], set_=updates), rows
    )


def main() -> None:
    restaurants, dishes = load_catalogue()
    intents = load_intents()
    with get_engine().begin() as connection:
        upsert(connection, Restaurant.__table__, restaurants)
        upsert(connection, Dish.__table__, dishes)
    print(
        f"Seeded {len(restaurants)} restaurants and {len(dishes)} dishes. Validated {len(intents)} intents."
    )


if __name__ == "__main__":
    main()
