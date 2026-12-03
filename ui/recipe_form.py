"""Форма добавления и редактирования рецепта (вёрстка в recipe_form.ui)."""
import sqlite3

from PyQt6 import uic
from PyQt6.QtWidgets import QComboBox, QDialog, QFileDialog, QMessageBox, QTableWidgetItem

from db import RecipeError, validate_recipe
from paths import ui_path
from ui.common import bind, selected_row, show_photo, stretch_column

UNITS = ["", "г", "кг", "мл", "л", "шт", "ч. л.", "ст. л.", "по вкусу"]


class RecipeForm(QDialog):
    """Одно окно и для добавления (recipe_id=None), и для редактирования."""

    def __init__(self, db, parent=None, recipe_id=None):
        super().__init__(parent)
        uic.loadUi(ui_path("recipe_form.ui"), self)
        self.db = db
        self.recipe_id = recipe_id
        self.photo_path = None     # относительный путь уже сохранённого фото
        self.new_photo_src = None  # выбранный, но ещё не скопированный файл
        self.setWindowTitle("Изменить рецепт" if recipe_id else "Новый рецепт")
        for cid, name in self.db.list_categories():
            self.category.addItem(name, cid)
        stretch_column(self.table, 0)
        show_photo(self.photo_label, None, 160, 120)
        for button, slot in ((self.btn_choose_photo, self.choose_photo),
                             (self.btn_remove_photo, self.remove_photo),
                             (self.btn_add_row, self.add_row), (self.btn_remove_row, self.remove_row),
                             (self.btn_save, self.save), (self.btn_cancel, self.reject)):
            bind(button, slot)
        if recipe_id:
            self._load(recipe_id)

    def _load(self, recipe_id):
        r = self.db.get_recipe(recipe_id)
        self.title_edit.setText(r["title"])
        self.category.setCurrentIndex(max(self.category.findData(r["category_id"]), 0))
        self.time_spin.setValue(r["cook_time"])
        self.servings_spin.setValue(r["servings"])
        self.steps.setPlainText(r["steps"])
        self.photo_path = r["photo_path"]
        show_photo(self.photo_label, self.db.photo_abs(self.photo_path), 160, 120)
        for ing in r["ingredients"]:
            amount = f"{ing['amount']:g}" if ing["amount"] else ""
            self.add_row(ing["name"], amount, ing["unit"])

    # ---------- ингредиенты ----------
    def add_row(self, name="", amount="", unit=""):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(name))
        self.table.setItem(row, 1, QTableWidgetItem(amount))
        combo = QComboBox()
        combo.setEditable(True)
        combo.addItems(UNITS)
        combo.setCurrentText(unit)
        self.table.setCellWidget(row, 2, combo)

    def remove_row(self):
        row = selected_row(self.table)
        if row < 0:
            row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)

    def _ingredients(self):
        """Строки таблицы; полностью пустые пропускаются."""
        result = []
        for row in range(self.table.rowCount()):
            name = self.table.item(row, 0).text() if self.table.item(row, 0) else ""
            amount = self.table.item(row, 1).text() if self.table.item(row, 1) else ""
            unit = self.table.cellWidget(row, 2).currentText()
            if name.strip() or amount.strip():
                result.append((name, amount, unit))
        return result

    # ---------- фото ----------
    def choose_photo(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите фото", "", "Фото (*.png *.jpg *.jpeg)")
        if path:
            self.new_photo_src = path
            show_photo(self.photo_label, path, 160, 120)

    def remove_photo(self):
        self.new_photo_src = None
        self.photo_path = None
        show_photo(self.photo_label, None, 160, 120)

    # ---------- сохранение ----------
    def save(self):
        data = {
            "title": self.title_edit.text(),
            "category_id": self.category.currentData(),
            "cook_time": self.time_spin.value(),
            "servings": self.servings_spin.value(),
            "steps": self.steps.toPlainText(),
            "ingredients": self._ingredients(),
            "photo_path": self.photo_path,
        }
        try:
            validate_recipe(data)  # сначала проверка, чтобы не копировать фото зря
            if self.new_photo_src:
                data["photo_path"] = self.db.save_photo(self.new_photo_src)
            if self.recipe_id:
                self.db.update_recipe(self.recipe_id, data)
            else:
                self.db.add_recipe(data)
        except RecipeError as e:
            QMessageBox.warning(self, "Ошибка ввода", str(e))
            return
        except (OSError, sqlite3.Error) as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить рецепт:\n{e}")
            return
        self.accept()
