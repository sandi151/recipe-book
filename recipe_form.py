"""Форма добавления и редактирования рецепта."""
import sqlite3

from PyQt6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                             QLineEdit, QMessageBox, QSpinBox, QTableWidgetItem, QTextEdit,
                             QVBoxLayout)

from db import RecipeError, validate_recipe
from ui.common import button, make_table, selected_row, show_photo

UNITS = ["", "г", "кг", "мл", "л", "шт", "ч. л.", "ст. л.", "по вкусу"]


class RecipeForm(QDialog):
    """Одно окно и для добавления (recipe_id=None), и для редактирования."""

    def __init__(self, db, parent=None, recipe_id=None):
        super().__init__(parent)
        self.db = db
        self.recipe_id = recipe_id
        self.photo_path = None   # относительный путь уже сохранённого фото
        self.new_photo_src = None  # выбранный, но ещё не скопированный файл
        self.setWindowTitle("Изменить рецепт" if recipe_id else "Новый рецепт")
        self.resize(620, 700)
        self._build()
        if recipe_id:
            self._load(recipe_id)

    def _build(self):
        self.title_edit = QLineEdit()
        self.category = QComboBox()
        for cid, name in self.db.list_categories():
            self.category.addItem(name, cid)
        self.time_spin = QSpinBox()
        self.time_spin.setRange(0, 1440)
        self.time_spin.setSuffix(" мин")
        self.servings_spin = QSpinBox()
        self.servings_spin.setRange(1, 100)
        self.photo_label = QLabel()
        show_photo(self.photo_label, None, 160, 120)
        self.table = make_table(["Продукт", "Количество", "Единица"], 0, editable=True)
        self.steps = QTextEdit()

        form = QFormLayout()
        form.addRow("Название:", self.title_edit)
        form.addRow("Категория:", self.category)
        form.addRow("Время:", self.time_spin)
        form.addRow("Порции:", self.servings_spin)

        photo_buttons = QVBoxLayout()
        photo_buttons.addWidget(button("Выбрать фото...", self.choose_photo))
        photo_buttons.addWidget(button("Убрать фото", self.remove_photo))
        photo_buttons.addStretch()
        photo_row = QHBoxLayout()
        photo_row.addWidget(self.photo_label)
        photo_row.addLayout(photo_buttons)
        photo_row.addStretch()

        row_buttons = QHBoxLayout()
        row_buttons.addWidget(button("Добавить ингредиент", self.add_row))
        row_buttons.addWidget(button("Удалить строку", self.remove_row))
        row_buttons.addStretch()

        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(button("Сохранить", self.save))
        bottom.addWidget(button("Отмена", self.reject))

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addLayout(photo_row)
        layout.addWidget(QLabel("Ингредиенты:"))
        layout.addWidget(self.table)
        layout.addLayout(row_buttons)
        layout.addWidget(QLabel("Шаги приготовления:"))
        layout.addWidget(self.steps)
        layout.addLayout(bottom)

    def _load(self, recipe_id):
        r = self.db.get_recipe(recipe_id)
        self.title_edit.setText(r["title"])
        index = self.category.findData(r["category_id"])
        self.category.setCurrentIndex(max(index, 0))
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
