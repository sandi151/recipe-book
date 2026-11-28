"""Запуск приложения «Мой рецептник»."""
import sys

from PyQt6.QtWidgets import QApplication

from db import Database
from ui.main_window import MainWindow
from ui.style import STYLE


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    db = Database()
    window = MainWindow(db)
    window.show()
    code = app.exec()
    db.close()
    sys.exit(code)


if __name__ == "__main__":
    main()
