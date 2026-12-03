"""Главное окно: таблица рецептов, поиск, фильтры, меню."""
import sqlite3

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
                             QSlider, QTableWidgetItem, QVBoxLayout, QWidget)

from ui.common import button, make_table, selected_row
from ui.finder_window import FinderWindow
from ui.recipe_card import RecipeCard
from ui.recipe_form import RecipeForm
from ui.shopping_window import ShoppingWindow


class MainWindow(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.setWindowTitle("Мой рецептник")
        self.resize(820, 560)
        self._build()
        self._build_menu()
        self.refresh()
        if db.count_recipes() == 0:
            QTimer.singleShot(0, self.offer_samples)  # F23

    def _build(self):
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по названию (Ctrl+F)")
        self.search.textChanged.connect(self.refresh)
        self.category = QComboBox()
        self.category.addItem("Все категории", None)
        for cid, name in self.db.list_categories():
            self.category.addItem(name, cid)
        self.category.currentIndexChanged.connect(self.refresh)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 24)  # шаг 10 минут: значение * 10 = 0..240
        self.slider.valueChanged.connect(self.refresh)
        self.time_label = QLabel()
        self.time_label.setMinimumWidth(110)

        filters = QHBoxLayout()
        filters.addWidget(self.search, 2)
        filters.addWidget(self.category, 1)
        filters.addWidget(self.slider, 1)
        filters.addWidget(self.time_label)

        self.table = make_table(["Название", "Категория", "Время", "Порции"], 0)
        self.table.itemSelectionChanged.connect(self.update_buttons)
        self.table.cellDoubleClicked.connect(lambda *_: self.open_recipe())

        self.btn_open = button("Открыть", self.open_recipe)
        self.btn_edit = button("Изменить", self.edit_recipe)
        self.btn_delete = button("Удалить", self.delete_recipe)
        buttons = QHBoxLayout()
        buttons.addWidget(button("Добавить", self.add_recipe))
        buttons.addWidget(self.btn_open)
        buttons.addWidget(self.btn_edit)
        buttons.addWidget(self.btn_delete)
        buttons.addStretch()
        buttons.addWidget(button("Что приготовить?", self.open_finder))
        buttons.addWidget(button("Список покупок", self.open_shopping))

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addLayout(filters)
        layout.addWidget(self.table)
        layout.addLayout(buttons)
        self.setCentralWidget(central)

        QShortcut(QKeySequence("Ctrl+F"), self).activated.connect(self.focus_search)

    def _build_menu(self):
        def action(text, slot, shortcut=None):
            a = QAction(text, self)
            a.triggered.connect(lambda _checked=False: slot())
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            return a

        recipe_menu = self.menuBar().addMenu("Рецепт")
        recipe_menu.addAction(action("Добавить", self.add_recipe, "Ctrl+N"))
        recipe_menu.addAction(action("Изменить", self.edit_recipe))
        recipe_menu.addAction(action("Удалить", self.delete_recipe))
        recipe_menu.addSeparator()
        recipe_menu.addAction(action("Выход", self.close))
        shop_menu = self.menuBar().addMenu("Покупки")
        shop_menu.addAction(action("Список покупок", self.open_shopping))
        shop_menu.addAction(action("Что приготовить?", self.open_finder))
        help_menu = self.menuBar().addMenu("Справка")
        help_menu.addAction(action("О программе", self.about))

    # ---------- данные ----------
    def refresh(self):
        minutes = self.slider.value() * 10
        self.time_label.setText(f"до {minutes} мин" if minutes else "любое время")
        rows = self.db.search_recipes(self.search.text(), self.category.currentData(), minutes)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            values = [r["title"], r["category"] or "", f"{r['cook_time']} мин", str(r["servings"])]
            for j, value in enumerate(values):
                item = QTableWidgetItem(value)
                if j == 0:
                    item.setData(Qt.ItemDataRole.UserRole, r["id"])
                self.table.setItem(i, j, item)
        self.statusBar().showMessage(f"Найдено рецептов: {len(rows)}")
        self.update_buttons()

    def update_buttons(self):
        has = selected_row(self.table) >= 0
        for b in (self.btn_open, self.btn_edit, self.btn_delete):
            b.setEnabled(has)

    def current_id(self):
        row = selected_row(self.table)
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole) if row >= 0 else None

    # ---------- действия ----------
    def add_recipe(self):
        if RecipeForm(self.db, self).exec():
            self.refresh()

    def edit_recipe(self):
        recipe_id = self.current_id()
        if recipe_id and RecipeForm(self.db, self, recipe_id).exec():
            self.refresh()

    def open_recipe(self):
        recipe_id = self.current_id()
        if recipe_id:
            RecipeCard(self.db, recipe_id, self).exec()

    def delete_recipe(self):
        recipe_id = self.current_id()
        if not recipe_id:
            return
        answer = QMessageBox.question(self, "Удаление", "Удалить рецепт?",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.db.delete_recipe(recipe_id)
        except (OSError, sqlite3.Error) as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось удалить рецепт:\n{e}")
        self.refresh()

    def open_finder(self):
        FinderWindow(self.db, self).exec()

    def open_shopping(self):
        ShoppingWindow(self.db, self).exec()

    def focus_search(self):
        self.search.setFocus()
        self.search.selectAll()

    def offer_samples(self):
        answer = QMessageBox.question(self, "Первый запуск",
                                      "База рецептов пуста. Добавить примеры рецептов?")
        if answer == QMessageBox.StandardButton.Yes:
            self.db.add_samples()
            self.refresh()

    def about(self):
        QMessageBox.about(self, "О программе", "Мой рецептник\nКаталог личных рецептов на Python и PyQt6.")

    def keyPressEvent(self, event):
        """Enter открывает выбранный рецепт, Delete удаляет (когда фокус в таблице)."""
        if self.table.hasFocus():
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.open_recipe()
                return
            if event.key() == Qt.Key.Key_Delete:
                self.delete_recipe()
                return
        super().keyPressEvent(event)
