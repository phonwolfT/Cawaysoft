from PyQt6.QtWidgets import QWidget, QHBoxLayout, QStackedWidget
from PyQt6.QtCore import Qt

from .components.sidebar import Sidebar
from .components.modern_scroll_area import ModernScrollArea
from .pages.inspection_page import InspectionPage
from .pages.defects_page import DefectsPage
from .pages.measures_page import MeasuresPage
from .pages.patterns_page import PatternsPage
from .pages.reports_page import ReportsPage
from .pages.settings_page import SettingsPage


class AppShell(QWidget):
    """Menú lateral + pantallas. Cada botón del menú muestra su pantalla.

        shell.inspection / defects / measures / patterns / reports / settings   (las pantallas)
        shell.show_page("defects")
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("AppShell")
        self.setStyleSheet("QWidget#AppShell { background-color: #F3F3F3; }")

        self.inspection = InspectionPage()
        self.defects = DefectsPage()
        self.measures = MeasuresPage()
        self.patterns = PatternsPage()
        self.reports = ReportsPage()
        self.settings = SettingsPage()

        # clave del menú -> pantalla
        self.pages = {
            "inspection": self.inspection,
            "defects": self.defects,
            "measures": self.measures,
            "patterns": self.patterns,
            "reports": self.reports,
            "settings": self.settings,
        }

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.sidebar = Sidebar()
        root.addWidget(self.sidebar)

        # Cada pantalla va dentro de su propio scroll (la barra queda al borde derecho)
        self.stack = QStackedWidget()
        self._index = {}
        for key, page in self.pages.items():
            self._index[key] = self.stack.addWidget(ModernScrollArea(page))
        root.addWidget(self.stack, 1)

        self.sidebar.item_selected.connect(self.show_page)
        self.show_page("inspection")

    def show_page(self, key: str) -> None:
        self.stack.setCurrentIndex(self._index[key])
        self.sidebar.set_active(key)
