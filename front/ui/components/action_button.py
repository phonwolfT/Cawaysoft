from typing import Callable, Optional

from PyQt6.QtWidgets import QPushButton
from PyQt6.QtCore import Qt


class ActionButton(QPushButton):
    """Botón de acción (ej. "Tomar foto frontal", "Disparar inspección").

    variant:
      - "primary"   : degradado naranja, texto blanco.
      - "secondary" : gris claro, texto oscuro (ej. "Iniciar video").
    Deshabilitado se ve atenuado (``setEnabled(False)``).
    """

    _STYLE = """
        ActionButton {
            border: none;
            border-radius: 10px;
            padding: 11px 18px;
            font-size: 13px;
            font-weight: 700;
            min-height: 24px;
        }
        ActionButton[variant="primary"] {
            color: #FFFFFF;
            background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #F97316, stop:1 #FF9A3C);
        }
        ActionButton[variant="primary"]:hover {
            background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #EA6A0A, stop:1 #FB8A24);
        }
        ActionButton[variant="primary"]:pressed {
            background-color: #D95F08;
        }
        ActionButton[variant="primary"]:disabled {
            color: #FFFFFF;
            background-color: #FAD3B0;
        }
        ActionButton[variant="secondary"] {
            color: #111827;
            background-color: #E5E7EB;
        }
        ActionButton[variant="secondary"]:hover {
            background-color: #D9DCE1;
        }
        ActionButton[variant="secondary"]:pressed {
            background-color: #CDD1D7;
        }
        ActionButton[variant="secondary"]:disabled {
            color: #9CA3AF;
            background-color: #EEF0F2;
        }
    """

    def __init__(
        self,
        text: str,
        on_click: Optional[Callable[[], None]] = None,
        variant: str = "primary",
        parent=None,
    ):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(self._STYLE)
        self.set_variant(variant)
        if on_click is not None:
            self.clicked.connect(lambda _checked=False: on_click())

    def set_text(self, text: str) -> None:
        self.setText(text)

    def set_variant(self, variant: str) -> None:
        self.setProperty("variant", variant)
        self.style().unpolish(self)
        self.style().polish(self)
