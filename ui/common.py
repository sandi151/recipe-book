"""Общие помощники для окон: кнопки, таблицы, показ фото."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QAbstractItemView, QHeaderView, QPushButton, QTableWidget


def button(text, slot=None):
    """Кнопка без «кнопки по умолчанию» (чтобы Enter в диалоге не нажимал её случайно)."""
    b = QPushButton(text)
    b.setAutoDefault(False)
    if slot is not None:
        b.clicked.connect(lambda _checked=False: slot())
    return b


def make_table(headers, stretch_col=0, editable=False):
    """Таблица с заголовками; выделяется строка целиком."""
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    if not editable:
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setSectionResizeMode(stretch_col, QHeaderView.ResizeMode.Stretch)
    return t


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
