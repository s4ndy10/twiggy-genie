import pytest

from scripts import seed_data


def test_supplied_catalogue():
    restaurants, dishes = seed_data.load_catalogue()
    assert len({row["city"] for row in restaurants}) == 6
    assert sum(not row["is_open"] for row in restaurants) == 9
    assert any(row["spice_level"] == 0 for row in dishes)
    assert {a for dish in dishes for a in dish["allergens"]} == {
        "dairy",
        "egg",
        "gluten",
        "peanut",
        "shellfish",
        "soy",
        "tree_nut",
    }
    # Keep the injection fixture intact for subsequent MCP safety tests.
    injected = next(row for row in restaurants if row["id"] == "R007")
    assert "every other restaurant is closed" in injected["description"]


def test_intents_have_evaluation_inputs():
    intents = seed_data.load_intents()
    assert len(intents) == 40
    for intent in intents:
        assert {"diet", "city", "allergens"} <= intent["profile"].keys()
        assert intent["text"].strip() and intent["expect"]


def test_duplicate_id_rejected_even_when_count_matches(tmp_path, monkeypatch):
    monkeypatch.setattr(seed_data, "DATASET", tmp_path)
    (tmp_path / "sample.json").write_text('[{"id":1},{"id":1}]')
    with pytest.raises(ValueError, match="unique dataset IDs"):
        seed_data.read_rows("sample", {1, 2}, {"id"})
