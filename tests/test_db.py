"""Автотесты базы данных и экспорта."""
import os

import pytest

from db import Database, RecipeError
from export import export_shopping_txt


@pytest.fixture
def db(tmp_path):
    d = Database(str(tmp_path / "test.db"), app_dir=str(tmp_path))
    yield d
    d.close()


def recipe(title="Омлет", ings=None, **kw):
    return {"title": title, "category_id": 1, "cook_time": 10, "servings": 2, "steps": "шаги",
            "ingredients": ings if ings is not None else [("Яйцо", 3, "шт"), ("соль", 0, "по вкусу")], **kw}


def test_categories_created(db):
    assert [n for _, n in db.list_categories()][0] == "Завтраки"
    assert len(db.list_categories()) == 7


def test_add_and_get(db):
    rid = db.add_recipe(recipe())
    r = db.get_recipe(rid)
    assert r["title"] == "Омлет" and r["category"] == "Завтраки"
    assert [i["name"] for i in r["ingredients"]] == ["яйцо", "соль"]


@pytest.mark.parametrize("bad", [
    recipe(title="  "),
    recipe(ings=[]),
    recipe(ings=[("яйцо", "abc", "шт")]),
    recipe(ings=[("яйцо", -1, "шт")]),
    recipe(ings=[("яйцо", 1, "шт"), ("  ЯЙЦО ", 2, "шт")]),
])
def test_invalid_input_rejected_and_db_clean(db, bad):
    with pytest.raises(RecipeError):
        db.add_recipe(bad)
    assert db.count_recipes() == 0
    assert db.conn.execute("SELECT COUNT(*) FROM ingredients").fetchone()[0] == 0


def test_comma_amount(db):
    rid = db.add_recipe(recipe(ings=[("мука", "0,5", "кг")]))
    assert db.get_recipe(rid)["ingredients"][0]["amount"] == 0.5


def test_update(db):
    rid = db.add_recipe(recipe())
    db.update_recipe(rid, recipe(title="Яичница", ings=[("яйцо", 2, "шт")]))
    r = db.get_recipe(rid)
    assert r["title"] == "Яичница" and len(r["ingredients"]) == 1
    # продукт «соль» больше нигде не нужен
    assert db.conn.execute("SELECT COUNT(*) FROM ingredients WHERE name='соль'").fetchone()[0] == 0


def test_delete_cascade_and_cleanup(db):
    rid = db.add_recipe(recipe())
    db.delete_recipe(rid)
    assert db.count_recipes() == 0
    assert db.conn.execute("SELECT COUNT(*) FROM recipe_ingredients").fetchone()[0] == 0
    assert db.conn.execute("SELECT COUNT(*) FROM ingredients").fetchone()[0] == 0


def test_ingredient_kept_while_in_shopping_list(db):
    rid = db.add_recipe(recipe())
    db.add_shopping_item("яйцо", "3 шт")
    db.delete_recipe(rid)
    assert db.conn.execute("SELECT COUNT(*) FROM ingredients WHERE name='яйцо'").fetchone()[0] == 1


def test_search_russian_case_insensitive(db):
    db.add_recipe(recipe(title="Борщ", category_id=2, cook_time=90))
    db.add_recipe(recipe(title="Блины", category_id=5, cook_time=30, ings=[("мука", 200, "г")]))
    assert [r["title"] for r in db.search_recipes("бор")] == ["Борщ"]
    assert [r["title"] for r in db.search_recipes("БЛИ")] == ["Блины"]
    assert [r["title"] for r in db.search_recipes(category_id=5)] == ["Блины"]
    assert [r["title"] for r in db.search_recipes(max_time=30)] == ["Блины"]
    assert len(db.search_recipes(max_time=0)) == 2


def test_photo_copy_and_delete(db, tmp_path):
    src = tmp_path / "pic.JPG"
    src.write_bytes(b"x")
    rel = db.save_photo(str(src))
    assert os.path.exists(db.photo_abs(rel))
    rid = db.add_recipe(recipe(photo_path=rel))
    db.delete_recipe(rid)
    assert not os.path.exists(db.photo_abs(rel))
    bad = tmp_path / "doc.txt"
    bad.write_text("x")
    with pytest.raises(RecipeError):
        db.save_photo(str(bad))


def test_photo_shared_not_deleted(db, tmp_path):
    src = tmp_path / "pic.png"
    src.write_bytes(b"x")
    rel = db.save_photo(str(src))
    a = db.add_recipe(recipe(title="А", photo_path=rel))
    db.add_recipe(recipe(title="Б", photo_path=rel))
    db.delete_recipe(a)
    assert os.path.exists(db.photo_abs(rel))


def test_find_by_products(db):
    db.add_recipe(recipe(title="Омлет", ings=[("яйцо", 3, "шт"), ("молоко", 100, "мл")]))
    db.add_recipe(recipe(title="Блины", ings=[("яйцо", 2, "шт"), ("мука", 200, "г"), ("молоко", 300, "мл"),
                                              ("соль", 0, "")]))
    res = db.find_by_products(["  ЯЙЦО", "Молоко"], 0)
    assert [r["title"] for r in res] == ["Омлет", "Блины"]
    assert res[0]["percent"] == 100 and res[0]["missing"] == []
    assert res[1]["percent"] == 50 and res[1]["missing"] == ["мука", "соль"]
    assert [r["title"] for r in db.find_by_products(["яйцо", "молоко"], 60)] == ["Омлет"]


def test_shopping_list(db):
    rid = db.add_recipe(recipe())
    assert db.add_recipe_to_shopping(rid) == 2
    db.add_recipe_to_shopping(rid)  # дубли не объединяются
    items = db.list_shopping()
    assert len(items) == 4 and items[0]["amount"] == "3 шт" and items[1]["amount"] == "по вкусу"
    db.set_bought(items[0]["id"], True)
    assert len(db.list_shopping(hide_bought=True)) == 3
    db.delete_bought()
    assert len(db.list_shopping()) == 3
    db.clear_shopping()
    assert db.list_shopping() == []
    with pytest.raises(RecipeError):
        db.add_shopping_item("   ")


def test_samples(db):
    db.add_samples()
    assert db.count_recipes() == 3


def test_export(db, tmp_path):
    db.add_shopping_item("молоко", "1 л")
    db.add_shopping_item("хлеб")
    items = db.list_shopping()
    db.set_bought(items[1]["id"], True)
    path = tmp_path / "list.txt"
    export_shopping_txt(str(path), db.list_shopping())
    assert path.read_text(encoding="utf-8") == "[ ] молоко — 1 л\n[x] хлеб\n"
