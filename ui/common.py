"""Общие помощники для окон: подключение кнопок, таблицы, показ фото."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QHeaderView


def bind(button, slot):
    """Подключает кнопку (или действие меню) к методу без аргументов."""
    signal = button.clicked if hasattr(button, "clicked") else button.triggered
    signal.connect(lambda _checked=False: slot())


def stretch_column(table, column):
    """Растягивает один столбец таблицы на всю свободную ширину."""
    table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)


def selected_row(table):
    """Номер выбранной строки или -1."""
    rows = table.selectionModel().selectedRows()
    return rows[0].row() if rows else -1


def show_photo(label, path, width=200, height=150):
    """Показывает фото в QLabel; если файла нет, пишет «Нет фото»."""
    pixmap = QPixmap(path) if path else QPixmap()
    label.setFixedSize(width, height)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    if pixmap.isNull():
        label.setPixmap(QPixmap())
        label.setText("Нет фото")
    else:
        label.setPixmap(pixmap.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation))
