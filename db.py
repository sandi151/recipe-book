"""Работа с базой данных SQLite: рецепты, список покупок, подбор по продуктам."""
import math
import os
import shutil
import sqlite3
import uuid

from paths import APP_DIR, DB_PATH

CATEGORIES = ["Завтраки", "Супы", "Основные блюда", "Салаты", "Выпечка", "Десерты", "Напитки"]
PHOTO_EXTENSIONS = (".png", ".jpg", ".jpeg")

SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    cook_time INTEGER NOT NULL DEFAULT 0,
    servings INTEGER NOT NULL DEFAULT 1,
    steps TEXT NOT NULL DEFAULT '',
    photo_path TEXT
);
CREATE TABLE IF NOT EXISTS ingredients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS recipe_ingredients (
    recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id),
    amount REAL NOT NULL DEFAULT 0,
    unit TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (recipe_id, ingredient_id)
);
CREATE TABLE IF NOT EXISTS shopping_list (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id),
    amount TEXT NOT NULL DEFAULT '',
    bought INTEGER NOT NULL DEFAULT 0
);
"""

SAMPLES = [
    {
        "title": "Омлет с молоком", "category": "Завтраки", "cook_time": 10, "servings": 2,
        "steps": "1. Взбейте яйца с молоком и солью.\n2. Растопите масло на сковороде.\n"
                 "3. Влейте смесь и готовьте под крышкой 5–7 минут.",
        "ingredients": [("яйцо", 3, "шт"), ("молоко", 100, "мл"), ("масло сливочное", 10, "г"),
                        ("соль", 0, "по вкусу")],
    },
    {
        "title": "Гречка с курицей", "category": "Основные блюда", "cook_time": 40, "servings": 3,
        "steps": "1. Нарежьте курицу, лук и морковь.\n2. Обжарьте курицу с овощами 10 минут.\n"
                 "3. Добавьте промытую гречку и воду (1:2), посолите.\n4. Варите под крышкой 20 минут.",
        "ingredients": [("гречка", 200, "г"), ("куриное филе", 300, "г"), ("лук", 1, "шт"),
                        ("морковь", 1, "шт"), ("масло растительное", 2, "ст. л."),
                        ("соль", 0, "по вкусу")],
    },
    {
        "title": "Греческий салат", "category": "Салаты", "cook_time": 15, "servings": 2,
        "steps": "1. Крупно нарежьте огурцы и помидоры.\n2. Добавьте фету и маслины.\n"
                 "3. Заправьте маслом и солью, аккуратно перемешайте.",
        "ingredients": [("огурец", 2, "шт"), ("помидор", 2, "шт"), ("сыр фета", 100, "г"),
                        ("маслины", 50, "г"), ("масло оливковое", 2, "ст. л."),
                        ("соль", 0, "по вкусу")],
    },
]


class RecipeError(ValueError):
    """Ошибка входных данных; текст можно показывать пользователю."""


def normalize(name):
    """Название продукта: без лишних пробелов и в нижнем регистре."""
    return " ".join(str(name).split()).lower()


def validate_recipe(data):
    """Проверяет рецепт (F5). Возвращает (название, очищенные ингредиенты) или бросает RecipeError."""
    title = (data.get("title") or "").strip()
    if not title:
        raise RecipeError("Введите название рецепта.")
    cleaned, seen = [], set()
    for name, amount, unit in data.get("ingredients") or []:
        norm = normalize(name)
        if not norm:
            raise RecipeError("У одного из ингредиентов не указан продукт.")
        try:
            value = float(str(amount).replace(",", ".")) if str(amount).strip() else 0.0
        except ValueError:
            raise RecipeError(f"Количество «{amount}» у продукта «{norm}» должно быть числом.")
        if not math.isfinite(value) or value < 0:
            raise RecipeError(f"Количество у продукта «{norm}» должно быть неотрицательным числом.")
        if norm in seen:
            raise RecipeError(f"Продукт «{norm}» указан в рецепте дважды.")
        seen.add(norm)
        cleaned.append((norm, value, (unit or "").strip()))
    if not cleaned:
        raise RecipeError("Добавьте хотя бы один ингредиент.")
    return title, cleaned


def format_amount(amount, unit):
    """Текст количества: «200 г», «по вкусу»."""
    if not amount:
        return unit or "по вкусу"
    return f"{amount:g} {unit}".strip()


class Database:
    """Все операции с базой данных."""

    def __init__(self, path=DB_PATH, app_dir=APP_DIR):
        self.app_dir = app_dir
        self.photos_dir = os.path.join(app_dir, "photos")
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        with self.conn:
            self.conn.executescript(SCHEMA)
            for name in CATEGORIES:
                self.conn.execute("INSERT OR IGNORE INTO categories (name) VALUES (?)", (name,))

    def close(self):
        self.conn.close()

    # ---------- вспомогательное ----------
    def _ingredient_id(self, name):
        self.conn.execute("INSERT OR IGNORE INTO ingredients (name) VALUES (?)", (name,))
        return self.conn.execute("SELECT id FROM ingredients WHERE name = ?", (name,)).fetchone()[0]

    def _cleanup_ingredients(self):
        """Удаляет продукты, которые больше нигде не используются."""
        self.conn.execute(
            "DELETE FROM ingredients WHERE id NOT IN (SELECT ingredient_id FROM recipe_ingredients) "
            "AND id NOT IN (SELECT ingredient_id FROM shopping_list)")

    def _save_ingredients(self, recipe_id, ingredients):
        self.conn.execute("DELETE FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,))
        for name, amount, unit in ingredients:
            self.conn.execute(
                "INSERT INTO recipe_ingredients (recipe_id, ingredient_id, amount, unit) VALUES (?, ?, ?, ?)",
                (recipe_id, self._ingredient_id(name), amount, unit))

    # ---------- фото ----------
    def save_photo(self, src_path):
        """Копирует фото в папку photos, возвращает относительный путь."""
        ext = os.path.splitext(src_path)[1].lower()
        if ext not in PHOTO_EXTENSIONS:
            raise RecipeError("Поддерживаются только фото png, jpg, jpeg.")
        os.makedirs(self.photos_dir, exist_ok=True)
        name = uuid.uuid4().hex + ext
        shutil.copy2(src_path, os.path.join(self.photos_dir, name))
        return "photos/" + name

    def photo_abs(self, rel_path):
        """Полный путь к фото по относительному."""
        return os.path.join(self.app_dir, *rel_path.split("/")) if rel_path else ""

    def _delete_photo_if_unused(self, rel_path):
        if not rel_path:
            return
        used = self.conn.execute("SELECT 1 FROM recipes WHERE photo_path = ?", (rel_path,)).fetchone()
        if not used:
            try:
                os.remove(self.photo_abs(rel_path))
            except OSError:
                pass

    # ---------- рецепты ----------
    def list_categories(self):
        """Список категорий: [(id, name)]."""
        rows = self.conn.execute("SELECT id, name FROM categories ORDER BY id").fetchall()
        return [(r["id"], r["name"]) for r in rows]

    def count_recipes(self):
        return self.conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]

    def add_recipe(self, data):
        """Добавляет рецепт, возвращает его id."""
        title, ingredients = validate_recipe(data)
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO recipes (title, category_id, cook_time, servings, steps, photo_path) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (title, data.get("category_id"), int(data.get("cook_time") or 0),
                 int(data.get("servings") or 1), data.get("steps") or "", data.get("photo_path")))
            self._save_ingredients(cur.lastrowid, ingredients)
        return cur.lastrowid

    def update_recipe(self, recipe_id, data):
        """Изменяет рецепт."""
        title, ingredients = validate_recipe(data)
        old = self.conn.execute("SELECT photo_path FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
        if old is None:
            raise RecipeError("Рецепт не найден.")
        with self.conn:
            self.conn.execute(
                "UPDATE recipes SET title=?, category_id=?, cook_time=?, servings=?, steps=?, photo_path=? "
                "WHERE id=?",
                (title, data.get("category_id"), int(data.get("cook_time") or 0),
                 int(data.get("servings") or 1), data.get("steps") or "", data.get("photo_path"), recipe_id))
            self._save_ingredients(recipe_id, ingredients)
            self._cleanup_ingredients()
        if old["photo_path"] != data.get("photo_path"):
            self._delete_photo_if_unused(old["photo_path"])

    def delete_recipe(self, recipe_id):
        """Удаляет рецепт, его ингредиенты и неиспользуемое фото."""
        row = self.conn.execute("SELECT photo_path FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
        with self.conn:
            self.conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
            self._cleanup_ingredients()
        if row:
            self._delete_photo_if_unused(row["photo_path"])

    def get_recipe(self, recipe_id):
        """Рецепт целиком (словарь) или None."""
        row = self.conn.execute(
            "SELECT r.*, c.name AS category FROM recipes r "
            "LEFT JOIN categories c ON c.id = r.category_id WHERE r.id = ?", (recipe_id,)).fetchone()
        if row is None:
            return None
        recipe = dict(row)
        recipe["ingredients"] = [dict(r) for r in self.conn.execute(
            "SELECT i.name, ri.amount, ri.unit FROM recipe_ingredients ri "
            "JOIN ingredients i ON i.id = ri.ingredient_id WHERE ri.recipe_id = ? ORDER BY ri.rowid",
            (recipe_id,))]
        return recipe

    def search_recipes(self, text="", category_id=None, max_time=0):
        """Поиск (F7–F9). Поиск по названию делается в Python, чтобы работал регистр русских букв."""
        sql = ("SELECT r.id, r.title, c.name AS category, r.cook_time, r.servings FROM recipes r "
               "LEFT JOIN categories c ON c.id = r.category_id WHERE 1=1")
        params = []
        if category_id:
            sql += " AND r.category_id = ?"
            params.append(category_id)
        if max_time:
            sql += " AND r.cook_time <= ?"
            params.append(max_time)
        rows = [dict(r) for r in self.conn.execute(sql + " ORDER BY r.title", params)]
        needle = text.strip().casefold()
        if needle:
            rows = [r for r in rows if needle in r["title"].casefold()]
        return rows

    def add_samples(self):
        """Добавляет примеры рецептов (F23)."""
        cats = {name: cid for cid, name in self.list_categories()}
        for s in SAMPLES:
            self.add_recipe({**s, "category_id": cats.get(s["category"])})

    # ---------- подбор по продуктам ----------
    def find_by_products(self, products, min_percent=0):
        """Рецепты с долей совпадения по продуктам, лучшие первыми (F15–F17)."""
        have = {normalize(p) for p in products if normalize(p)}
        result = []
        for r in self.conn.execute("SELECT id, title FROM recipes"):
            names = {row[0] for row in self.conn.execute(
                "SELECT i.name FROM recipe_ingredients ri JOIN ingredients i ON i.id = ri.ingredient_id "
                "WHERE ri.recipe_id = ?", (r["id"],))}
            if not names:
                continue
            percent = round(100 * len(names & have) / len(names))
            if percent >= min_percent:
                result.append({"id": r["id"], "title": r["title"], "have": len(names & have),
                               "total": len(names), "percent": percent,
                               "missing": sorted(names - have)})
        result.sort(key=lambda x: (-x["percent"], x["title"].casefold()))
        return result

    # ---------- список покупок ----------
    def add_shopping_item(self, name, amount=""):
        """Добавляет строку в список покупок (одинаковые не объединяются)."""
        norm = normalize(name)
        if not norm:
            raise RecipeError("Введите название продукта.")
        with self.conn:
            self.conn.execute("INSERT INTO shopping_list (ingredient_id, amount) VALUES (?, ?)",
                              (self._ingredient_id(norm), (amount or "").strip()))

    def add_recipe_to_shopping(self, recipe_id):
        """Добавляет все ингредиенты рецепта в список покупок (F13), возвращает их число."""
        recipe = self.get_recipe(recipe_id)
        if recipe is None:
            raise RecipeError("Рецепт не найден.")
        for ing in recipe["ingredients"]:
            self.add_shopping_item(ing["name"], format_amount(ing["amount"], ing["unit"]))
        return len(recipe["ingredients"])

    def list_shopping(self, hide_bought=False):
        """Список покупок: [{id, name, amount, bought}]."""
        sql = ("SELECT s.id, i.name, s.amount, s.bought FROM shopping_list s "
               "JOIN ingredients i ON i.id = s.ingredient_id")
        if hide_bought:
            sql += " WHERE s.bought = 0"
        return [dict(r) for r in self.conn.execute(sql + " ORDER BY s.id")]

    def set_bought(self, item_id, bought):
        with self.conn:
            self.conn.execute("UPDATE shopping_list SET bought = ? WHERE id = ?", (1 if bought else 0, item_id))

    def delete_bought(self):
        with self.conn:
            self.conn.execute("DELETE FROM shopping_list WHERE bought = 1")
            self._cleanup_ingredients()

    def clear_shopping(self):
        with self.conn:
            self.conn.execute("DELETE FROM shopping_list")
            self._cleanup_ingredients()
