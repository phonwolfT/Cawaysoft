from typing import Iterable, Tuple

from PyQt6.QtWidgets import QWidget, QLabel, QFrame, QVBoxLayout, QGridLayout, QSizePolicy
from PyQt6.QtCore import Qt

from .flow_layout import FlowLayout


class ChipList(QWidget):
    """Etiquetas redondeadas (ej. patrones encontrados). Saltan de línea solas.

        chips.set_items(["Rombos andinos - pecho", "Franja horizontal - hombros"])
    """

    _CSS = ("font-size: 10px; color: #9A3412; background-color: #FFF4EA; "
            "border: 1px solid #F9C79B; border-radius: 10px; padding: 3px 9px;")

    def __init__(self, items: Iterable[str] = (), empty_text: str = "Sin patrones detectados.", parent=None):
        super().__init__(parent)
        self._empty_text = empty_text
        self._flow = FlowLayout(self, hspacing=6, vspacing=6)
        self.set_items(items)

    def set_items(self, items: Iterable[str]) -> None:
        while self._flow.count():
            w = self._flow.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        items = list(items)
        if not items:
            lbl = QLabel(self._empty_text)
            lbl.setStyleSheet("font-size: 11px; color: #6B7280;")
            self._flow.addWidget(lbl)
            return
        for text in items:
            chip = QLabel(text)
            chip.setStyleSheet(self._CSS)
            self._flow.addWidget(chip)


class ColorPalette(QWidget):
    """Cuadrícula de colores: muestra de color + nombre + código HEX.

        palette.set_colors([("Azul marino", "#2B4A7A"), ("Terracota", "#C8643C")])
    """

    def __init__(self, colors: Iterable[Tuple[str, str]] = (), columns: int = 2,
                 empty_text: str = "Sin colores detectados.", parent=None):
        super().__init__(parent)
        self._columns = columns
        self._empty_text = empty_text
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(12)
        self._grid.setVerticalSpacing(10)
        for c in range(columns):
            self._grid.setColumnStretch(c, 1)
        self.set_colors(colors)

    def set_colors(self, colors: Iterable[Tuple[str, str]]) -> None:
        while self._grid.count():
            w = self._grid.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        colors = list(colors)
        if not colors:
            lbl = QLabel(self._empty_text)
            lbl.setStyleSheet("font-size: 11px; color: #6B7280;")
            self._grid.addWidget(lbl, 0, 0)
            return
        for i, (name, hex_code) in enumerate(colors):
            self._grid.addWidget(self._swatch(name, hex_code), i // self._columns, i % self._columns)

    @staticmethod
    def _swatch(name: str, hex_code: str) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        color = QFrame()
        color.setFixedHeight(40)
        color.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        color.setStyleSheet(f"background-color: {hex_code}; border-radius: 6px; border: none;")
        lbl_name = QLabel(name)
        lbl_name.setStyleSheet("font-size: 11px; color: #111827;")
        lbl_hex = QLabel(hex_code.upper())
        lbl_hex.setStyleSheet("font-size: 9px; color: #6B7280;")
        lay.addWidget(color)
        lay.addWidget(lbl_name)
        lay.addWidget(lbl_hex)
        return box
