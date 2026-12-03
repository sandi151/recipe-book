"""Единое оформление приложения (CSS для Qt, F26)."""

STYLE = """
QWidget { font-size: 13px; }
QPushButton {
    background-color: #e8743b; color: white; border: none;
    padding: 6px 14px; border-radius: 4px;
}
QPushButton:hover { background-color: #d4622c; }
QPushButton:disabled { background-color: #cfcfcf; color: #888; }
QTableWidget { gridline-color: #e0e0e0; selection-background-color: #fbd9c7; selection-color: black; }
QHeaderView::section {
    background-color: #f3ece6; padding: 5px; border: none;
    border-bottom: 1px solid #d8cfc7; font-weight: bold;
}
QGroupBox { font-weight: bold; }
"""
