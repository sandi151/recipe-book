"""Список покупок (вёрстка в shopping_window.ui)."""
import sqlite3

from PyQt6 import uic
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QCheckBox, QDialog, QFileDialog, QInputDialog, QMessageBox, QTableWidgetItem

from db import RecipeError
from export import export_shopping_txt
from paths import ui_path
from ui.common import bind, stretch_column


class ShoppingWindow(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        uic.loadUi(ui_path("shopping_window.ui"), self)
        self.db = db
        stretch_column(self.table, 1)
        self.hide_bought.toggled.connect(self.refresh)
        for button, slot in ((self.btn_add, self.add_item), (self.btn_delete_bought, self.delete_bought),
                             (self.btn_clear, self.clear_all), (self.btn_export, self.export_txt),
                             (self.btn_close, self.accept)):
            bind(button, slot)
        self.refresh()

    def refresh(self):
        items = self.db.list_shopping(self.hide_bought.isChecked())
        self.table.setRowCount(len(items))
        for row, item in enumerate(items):
            box = QCheckBox()
            box.setChecked(bool(item["bought"]))
            box.toggled.connect(lambda checked, i=item["id"]: self.set_bought(i, checked))
            self.table.setCellWidget(row, 0, box)
            self.table.setItem(row, 1, QTableWidgetItem(item["name"]))
            self.table.setItem(row, 2, QTableWidgetItem(item["amount"]))

    def set_bought(self, item_id, checked):
        self.db.set_bought(item_id, checked)
        if self.hide_bought.isChecked():
            QTimer.singleShot(0, self.refresh)  # строка исчезает после выхода из обработчика

    def add_item(self):
        name, ok = QInputDialog.getText(self, "Добавить продукт", "Название продукта:")
        if not ok:
            return
        try:
            self.db.add_shopping_item(name)
        except RecipeError as e:
            QMessageBox.warning(self, "Ошибка ввода", str(e))
            return
        self.refresh()

    def delete_bought(self):
        self.db.delete_bought()
        self.refresh()

    def clear_all(self):
        answer = QMessageBox.question(self, "Очистить список", "Удалить все продукты из списка?")
        if answer == QMessageBox.StandardButton.Yes:
            self.db.clear_shopping()
            self.refresh()

    def export_txt(self):
        path, _ = QFileDialog.getSaveFileName(self, "Экспорт списка покупок", "shopping.txt",
                                              "Текстовый файл (*.txt)")
        if not path:
            return
        try:
            export_shopping_txt(path, self.db.list_shopping())
        except (OSError, sqlite3.Error) as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{e}")
            return
        QMessageBox.information(self, "Экспорт", "Список покупок сохранён.")
