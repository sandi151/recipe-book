"""Пути к файлам приложения (работают и из исходников, и из exe)."""
import os
import sys

FROZEN = getattr(sys, "frozen", False)

# Папка, рядом с которой лежат база данных и фото
APP_DIR = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.abspath(__file__))
# Папка с ресурсами (.ui-файлы); в onefile-exe PyInstaller распаковывает их во временную папку
RES_DIR = getattr(sys, "_MEIPASS", APP_DIR)

DB_PATH = os.path.join(APP_DIR, "recipes.db")


def ui_path(name):
    """Полный путь к .ui-файлу из папки ui."""
    return os.path.join(RES_DIR, "ui", name)
