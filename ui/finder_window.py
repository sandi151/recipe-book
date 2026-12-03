"""Окно «Что приготовить?»: подбор рецептов по имеющимся продуктам."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMessageBox,
                             QSpinBox, QTableWidgetItem, QVBoxLayout)

from ui.common import button, make_table, selected_row
from ui.recipe_card import RecipeCard


class FinderWindow(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Что приготовить?")
        self.resize(680, 620)

        self.product_edit = QLineEdit()
        self.product_edit.setPlaceholderText("Продукт, как в рецептах (например, яйцо)")
        self.product_edit.returnPressed.connect(self.add_product)
        self.products = QListWidget()
        self.products.setMaximumHeight(110)
        self.min_percent = QSpinBox()
        self.min_percent.setRange(0, 100)
        self.min_percent.setSingleStep(10)
        self.min_percent.setValue(50)
        self.min_percent.setSuffix(" %")
        self.table = make_table(["Рецепт", "Совпадение", "Не хватает"], 2)
        self.table.cellDoubleClicked.connect(lambda *_: self.open_recipe())

        add_row = QHBoxLayout()
        add_row.addWidget(self.product_edit, 1)
        add_row.addWidget(button("Добавить", self.add_product))
        list_buttons = QHBoxLayout()
        list_buttons.addWidget(button("Убрать выбранный", self.remove_product))
        list_buttons.addWidget(button("Очистить", self.products.clear))
        list_buttons.addStretch()
        percent_row = QHBoxLayout()
        percent_row.addWidget(QLabel("Минимальное совпадение:"))
        percent_row.addWidget(self.min_percent)
        percent_row.addStretch()
        bottom = QHBoxLayout()
        bottom.addWidget(button("Подобрать", self.find))
        bottom.addWidget(button("Открыть рецепт", self.open_recipe))
        bottom.addStretch()
        bottom.addWidget(button("Закрыть", self.accept))

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Мои продукты:"))
        layout.addLayout(add_row)
        layout.addWidget(self.products)
        layout.addLayout(list_buttons)
        layout.addLayout(percent_row)
        layout.addWidget(self.table, 1)
        layout.addLayout(bottom)

    def add_product(self):
        text = " ".join(self.product_edit.text().split())
        if text:
            self.products.addItem(text)
        self.product_edit.clear()

    def remove_product(self):
        row = self.products.currentRow()
        if row >= 0:
            self.products.takeItem(row)

    def find(self):
        names = [self.products.item(i).text() for i in range(self.products.count())]
        if not names:
            QMessageBox.information(self, "Что приготовить?", "Сначала добавьте продукты.")
            return
        results = self.db.find_by_products(names, self.min_percent.value())
        self.table.setRowCount(len(results))
        for row, r in enumerate(results):
            title = QTableWidgetItem(r["title"])
            title.setData(Qt.ItemDataRole.UserRole, r["id"])
            self.table.setItem(row, 0, title)
            self.table.setItem(row, 1, QTableWidgetItem(f"{r['have']} из {r['total']} ({r['percent']}%)"))
            self.table.setItem(row, 2, QTableWidgetItem(", ".join(r["missing"]) or "всё есть"))
        if not results:
            QMessageBox.information(self, "Что приготовить?", "Подходящих рецептов не найдено.")

    def open_recipe(self):
        row = selected_row(self.table)
        if row < 0:
            QMessageBox.information(self, "Что приготовить?", "Выберите рецепт в таблице.")
            return
        RecipeCard(self.db, self.table.item(row, 0).data(Qt.ItemDataRole.UserRole), self).exec()
