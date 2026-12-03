"""Окно «Что приготовить?»: подбор рецептов по продуктам (вёрстка в finder_window.ui)."""
from PyQt6 import uic
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QMessageBox, QTableWidgetItem

from paths import ui_path
from ui.common import bind, selected_row, stretch_column
from ui.recipe_card import RecipeCard


class FinderWindow(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        uic.loadUi(ui_path("finder_window.ui"), self)
        self.db = db
        stretch_column(self.table, 2)
        self.product_edit.returnPressed.connect(self.add_product)
        self.table.cellDoubleClicked.connect(lambda *_: self.open_recipe())
        for button, slot in ((self.btn_add, self.add_product), (self.btn_remove, self.remove_product),
                             (self.btn_clear, self.products.clear), (self.btn_find, self.find),
                             (self.btn_open, self.open_recipe), (self.btn_close, self.accept)):
            bind(button, slot)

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
