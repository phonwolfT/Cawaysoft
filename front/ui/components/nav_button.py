from typing import Callable, Optional, Union

from PyQt6.QtWidgets import QPushButton
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import Qt, QSize


class NavButton(QPushButton):
    """Botón de navegación lateral (sidebar) con icono + texto.

    Estados:
      - Normal : fondo transparente, texto gris claro.
      - Hover  : fondo gris suave con esquinas redondeadas.
      - Activo : barra naranja a la izquierda, texto en negrita y fondo sutil.

    Uso:
        btn = NavButton("Patrones y colores", icon="assets/icons/grid.svg",
                        on_click=self.show_patterns)
        btn.set_active(True)

    También puede conectarse de forma normal: ``btn.clicked.connect(fn)``.
    """

    ACCENT = "#F97316"          # naranja de la barra activa
    TEXT = "#D1D5DB"            # texto normal
    TEXT_ACTIVE = "#FFFFFF"     # texto activo
    BG_HOVER = "#2A2D33"        # fondo en hover
    BG_ACTIVE = "#25282E"       # fondo del botón activo

    _STYLE = f"""
        NavButton {{
            background-color: transparent;
            border: none;
            border-left: 3px solid transparent;
            border-radius: 8px;
            color: {TEXT};
            font-size: 13px;
            font-weight: 500;
            text-align: left;
            padding: 8px 14px;
            min-height: 22px;
        }}
        NavButton:hover {{
            background-color: {BG_HOVER};
            color: {TEXT_ACTIVE};
        }}
        NavButton:pressed {{
            background-color: #1E2126;
        }}
        NavButton[active="true"] {{
            background-color: {BG_ACTIVE};
            border-left: 3px solid {ACCENT};
            color: {TEXT_ACTIVE};
            font-weight: 700;
        }}
        NavButton[active="true"]:hover {{
            background-color: {BG_HOVER};
        }}
    """

    def __init__(
        self,
        text: str,
        icon: Optional[Union[str, QIcon]] = None,
        on_click: Optional[Callable[[], None]] = None,
        active: bool = False,
        icon_size: int = 18,
        parent=None,
    ):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlat(True)
        self.setStyleSheet(self._STYLE)

        self.setIconSize(QSize(icon_size, icon_size))
        if icon is not None:
            self.set_icon(icon)

        self.set_active(active)

        if on_click is not None:
            self.clicked.connect(lambda _checked=False: on_click())

    def set_text(self, text: str) -> None:
        """Cambia el texto del botón en cualquier momento."""
        self.setText(text)

    def set_icon(self, icon: Optional[Union[str, QIcon]]) -> None:
        """Cambia el icono (ruta o QIcon). Con ``None`` lo quita."""
        if icon is None:
            self.setIcon(QIcon())
        else:
            self.setIcon(icon if isinstance(icon, QIcon) else QIcon(icon))

    def set_active(self, active: bool) -> None:
        """Marca/desmarca el botón como activo y refresca el estilo."""
        self.setProperty("active", "true" if active else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def is_active(self) -> bool:
        return self.property("active") == "true"
