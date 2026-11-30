from typing import Iterable, Optional

from PyQt6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel
from PyQt6.QtCore import pyqtSignal

from .option_selector import OptionSelector


class ProductionSpecCard(QFrame):
    """Tarjeta "Especificación de producción": selección de género y talla.

        spec = ProductionSpecCard()
        spec.selection_changed.connect(...)
        spec.gender(), spec.size(), spec.is_complete()
    """

    selection_changed = pyqtSignal()

    def __init__(
        self,
        title: str = "Especificación de producción",
        genders: Iterable[str] = ("Femenino", "Masculino"),
        sizes: Iterable[str] = ("XS", "S", "M", "L", "XL"),
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("SpecCard")
        self.setStyleSheet("""
            QFrame#SpecCard { background-color: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 14px; }
            QFrame#SpecCard QLabel { background: transparent; border: none; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 16)
        root.setSpacing(12)

        self._lbl_title = QLabel(title)
        self._lbl_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #111827;")
        root.addWidget(self._lbl_title)

        self.gender_selector = OptionSelector(genders, shape="pill")
        self.size_selector = OptionSelector(sizes, shape="circle")
        root.addLayout(self._row("Género", self.gender_selector))
        root.addLayout(self._row("Talla", self.size_selector))

        self.gender_selector.changed.connect(lambda _v: self.selection_changed.emit())
        self.size_selector.changed.connect(lambda _v: self.selection_changed.emit())

    @staticmethod
    def _row(text: str, selector: OptionSelector) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)
        lbl = QLabel(text)
        lbl.setFixedWidth(52)
        lbl.setStyleSheet("font-size: 12px; color: #111827;")
        row.addWidget(lbl)
        row.addWidget(selector, 1)
        return row

    def gender(self) -> Optional[str]:
        return self.gender_selector.value()

    def size(self) -> Optional[str]:
        return self.size_selector.value()

    def is_complete(self) -> bool:
        return self.gender() is not None and self.size() is not None

    def clear(self) -> None:
        self.gender_selector.clear()
        self.size_selector.clear()
        self.selection_changed.emit()
