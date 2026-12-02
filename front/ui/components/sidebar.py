import os
from typing import Dict, Iterable, Optional, Tuple

from PyQt6.QtWidgets import QFrame, QVBoxLayout, QLabel
from PyQt6.QtCore import pyqtSignal

from .nav_button import NavButton

_ICONS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "icons")


def icon_path(name: str) -> str:
    """Ruta de un icono de assets/icons (sin extensión), ej. icon_path('home')."""
    return os.path.join(_ICONS_DIR, f"{name}.svg")


# (clave, texto, icono)  -> todo editable desde fuera
DEFAULT_ITEMS = [
    ("companies", "Unidades productivas", icon_path("home")),
    ("company", "Empresa", icon_path("grid")),
    ("inspection", "Inspección", icon_path("camera")),
    ("defects", "Defectos", icon_path("search")),
    ("measures", "Medidas", icon_path("ruler")),
    ("patterns", "Patrones y colores", icon_path("grid")),
    ("reports", "Reportes PDF", icon_path("file-text")),
]
DEFAULT_FOOTER = ("settings", "Configuración", icon_path("settings"))


class Sidebar(QFrame):
    """Menú lateral oscuro: título, botones de navegación y pie (configuración + versión).

        side = Sidebar(menu_title="Menú",
                       items=[("inspection", "Inspección", "ruta/icono.svg"), ...],
                       footer_item=("settings", "Configuración", "ruta.svg"),
                       footer_lines=["v1.0 · PyQt6", "Operador: turno A"])
        side.item_selected.connect(lambda key: ...)
        side.set_active("inspection")
        side.button("defects").set_text("Fallas")     # cambiar texto
        side.button("defects").set_icon("otro.svg")   # cambiar icono
    """

    item_selected = pyqtSignal(str)

    def __init__(
        self,
        menu_title: str = "Menú",
        items: Optional[Iterable[Tuple[str, str, object]]] = None,
        footer_item: Optional[Tuple[str, str, object]] = DEFAULT_FOOTER,
        footer_lines: Optional[Iterable[str]] = ("v1.0 · PyQt6", "Operador: turno A"),
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(220)
        self.setStyleSheet("""
            QFrame#Sidebar { background-color: #111111; }
            QFrame#Sidebar QLabel { background: transparent; }
            QFrame#SidebarSep { background-color: #2A2A2A; max-height: 1px; min-height: 1px; border: none; }
        """)
        self._buttons: Dict[str, NavButton] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 18, 10, 14)
        layout.setSpacing(4)

        self._lbl_menu = QLabel(menu_title)
        self._lbl_menu.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: 600; padding: 0 6px 8px 6px;")
        layout.addWidget(self._lbl_menu)

        for key, text, icon in (items if items is not None else DEFAULT_ITEMS):
            layout.addWidget(self._make_button(key, text, icon))

        layout.addStretch()

        sep = QFrame()
        sep.setObjectName("SidebarSep")
        layout.addWidget(sep)

        if footer_item:
            key, text, icon = footer_item
            layout.addWidget(self._make_button(key, text, icon))

        self._footer_labels = []
        for line in footer_lines or []:
            lbl = QLabel(line)
            lbl.setStyleSheet("color: #D1D5DB; font-size: 10px; padding: 0 6px;")
            layout.addWidget(lbl)
            self._footer_labels.append(lbl)

    def _make_button(self, key: str, text: str, icon) -> NavButton:
        btn = NavButton(text, icon=icon)
        btn.clicked.connect(lambda _c=False, k=key: self._on_clicked(k))
        self._buttons[key] = btn
        return btn

    def _on_clicked(self, key: str) -> None:
        self.set_active(key)
        self.item_selected.emit(key)

    # ---- API pública -------------------------------------------------
    def button(self, key: str) -> NavButton:
        return self._buttons[key]

    def set_active(self, key: Optional[str]) -> None:
        """Deja activo solo el botón `key` (o ninguno con None)."""
        for k, btn in self._buttons.items():
            btn.set_active(k == key)

    def set_menu_title(self, text: str) -> None:
        self._lbl_menu.setText(text)



