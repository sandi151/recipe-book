"""Карточка рецепта: фото, ингредиенты, шаги и таймер (вёрстка в recipe_card.ui)."""
import html
import sqlite3

from PyQt6 import uic
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QDialog, QMessageBox, QTableWidgetItem

from db import RecipeError, format_amount
from paths import ui_path
from ui.common import bind, show_photo, stretch_column


class RecipeCard(QDialog):
    def __init__(self, db, recipe_id, parent=None):
        super().__init__(parent)
        uic.loadUi(ui_path("recipe_card.ui"), self)
        self.db = db
        self.recipe_id = recipe_id
        self.recipe = db.get_recipe(recipe_id)
        self.remaining = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self._fill()
        for button, slot in ((self.btn_start, self.start), (self.btn_pause, self.pause),
                             (self.btn_reset, self.reset), (self.btn_shopping, self.to_shopping),
                             (self.btn_close, self.accept)):
            bind(button, slot)
        self.minutes.valueChanged.connect(self._minutes_changed)

    def _fill(self):
        r = self.recipe
        self.setWindowTitle(r["title"])
        self.title_label.setText(f"<h2>{html.escape(r['title'])}</h2>")
        self.info_label.setText(f"Категория: {r['category'] or '—'}   |   Время: {r['cook_time']} мин   |   "
                                f"Порции: {r['servings']}")
        show_photo(self.photo_label, self.db.photo_abs(r["photo_path"]), 220, 160)

        stretch_column(self.ingredients, 0)
        self.ingredients.setRowCount(len(r["ingredients"]))
        for i, ing in enumerate(r["ingredients"]):
            self.ingredients.setItem(i, 0, QTableWidgetItem(ing["name"]))
            self.ingredients.setItem(i, 1, QTableWidgetItem(format_amount(ing["amount"], ing["unit"])))
        self.steps.setPlainText(r["steps"] or "Шаги не указаны.")

        self.minutes.setValue(min(max(r["cook_time"], 1), 1440))
        self._show_time(self.minutes.value() * 60)

    # ---------- таймер ----------
    def _show_time(self, seconds):
        self.lcd.display(f"{seconds // 60:02d}:{seconds % 60:02d}")

    def _minutes_changed(self):
        if not self.timer.isActive() and self.remaining == 0:
            self._show_time(self.minutes.value() * 60)

    def start(self):
        if self.timer.isActive():
            return
        if self.remaining <= 0:
            self.remaining = self.minutes.value() * 60
        self.timer.start(1000)

    def pause(self):
        self.timer.stop()

    def reset(self):
        self.timer.stop()
        self.remaining = 0
        self._show_time(self.minutes.value() * 60)

    def tick(self):
        self.remaining -= 1
        self._show_time(max(self.remaining, 0))
        if self.remaining <= 0:
            self.timer.stop()
            self.remaining = 0
            QMessageBox.information(self, "Таймер", "Время вышло! Блюдо готово.")

    # ---------- покупки ----------
    def to_shopping(self):
        try:
            count = self.db.add_recipe_to_shopping(self.recipe_id)
        except (RecipeError, sqlite3.Error) as e:
            QMessageBox.critical(self, "Ошибка", str(e))
            return
        QMessageBox.information(self, "Список покупок", f"Добавлено продуктов: {count}.")
