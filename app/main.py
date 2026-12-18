import os
import sys

# Build windowed (tanpa console) tidak punya stdout/stderr; library yang
# print atau memberi warning akan crash bila keduanya None.
for _name in ("stdout", "stderr"):
    if getattr(sys, _name) is None:
        setattr(sys, _name, open(os.devnull, "w"))

from PyQt6.QtWidgets import QApplication, QVBoxLayout, QWidget

from app import theme
from app.catalog_page import CatalogPage
from core.config import APP_NAME
from core.version import APP_VERSION


class MainWindow(QWidget):

    def __init__(self):
        super().__init__()

        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1320, 820)
        self.setMinimumSize(1000, 640)
        self.setStyleSheet(theme.SHELL_STYLE)

        self.catalog_page = CatalogPage()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.catalog_page)


def main():

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    theme.apply_app_font(app)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
