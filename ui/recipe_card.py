"""Карточка рецепта: фото, ингредиенты, шаги и таймер."""
import html
import sqlite3

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (QDialog, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLCDNumber,
                             QMessageBox, QSpinBox, QTableWidgetItem, QTabWidget, QTextBrowser,
                             QVBoxLayout)

from db import RecipeError, format_amount
from ui.common import button, make_table, show_photo


class RecipeCard(QDialog):
    def __init__(self, db, recipe_id, parent=None):
        super().__init__(parent)
        self.db = db
        self.recipe_id = recipe_id
        self.recipe = db.get_recipe(recipe_id)
        self.remaining = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.setWindowTitle(self.recipe["title"])
        self.resize(640, 640)
        self._build()

    def _build(self):
        r = self.recipe
        title = QLabel(f"<h2>{html.escape(r['title'])}</h2>")
        info = QLabel(f"Категория: {r['category'] or '—'}   |   Время: {r['cook_time']} мин   |   "
                      f"Порции: {r['servings']}")
        photo = QLabel()
        show_photo(photo, self.db.photo_abs(r["photo_path"]), 220, 160)

        head = QHBoxLayout()
        head_text = QVBoxLayout()
        head_text.addWidget(title)
        head_text.addWidget(info)
        head_text.addStretch()
        head.addLayout(head_text, 1)
        head.addWidget(photo)

        ingredients = make_table(["Продукт", "Количество"], 0)
        ingredients.setRowCount(len(r["ingredients"]))
        for i, ing in enumerate(r["ingredients"]):
            ingredients.setItem(i, 0, QTableWidgetItem(ing["name"]))
            ingredients.setItem(i, 1, QTableWidgetItem(format_amount(ing["amount"], ing["unit"])))
        steps = QTextBrowser()
        steps.setPlainText(r["steps"] or "Шаги не указаны.")
        tabs = QTabWidget()
        tabs.addTab(ingredients, "Ингредиенты")
        tabs.addTab(steps, "Приготовление")

        layout = QVBoxLayout(self)
        layout.addLayout(head)
        layout.addWidget(tabs, 1)
        layout.addWidget(self._build_timer())
        bottom = QHBoxLayout()
        bottom.addWidget(button("В список покупок", self.to_shopping))
        bottom.addStretch()
        bottom.addWidget(button("Закрыть", self.accept))
        layout.addLayout(bottom)

    def _build_timer(self):
        box = QGroupBox("Таймер приготовления")
        self.lcd = QLCDNumber()
        self.lcd.setDigitCount(5)
        self.lcd.setMinimumHeight(60)
        self.minutes = QSpinBox()
        self.minutes.setRange(1, 1440)
        self.minutes.setSuffix(" мин")
        self.minutes.setValue(min(max(self.recipe["cook_time"], 1), 1440))
        self.minutes.valueChanged.connect(self._minutes_changed)
        self._show_time(self.minutes.value() * 60)

        grid = QGridLayout(box)
        grid.addWidget(self.lcd, 0, 0, 1, 4)
        grid.addWidget(self.minutes, 1, 0)
        grid.addWidget(button("Старт", self.start), 1, 1)
        grid.addWidget(button("Пауза", self.pause), 1, 2)
        grid.addWidget(button("Сброс", self.reset), 1, 3)
        return box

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
