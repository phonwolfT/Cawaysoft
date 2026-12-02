from typing import Iterable, Optional

from PyQt6.QtWidgets import QWidget, QHBoxLayout, QPushButton, QButtonGroup, QSizePolicy
from PyQt6.QtCore import Qt, pyqtSignal


class OptionSelector(QWidget):
    """Grupo de opciones de selección única. La elegida se pone naranja al hacer clic.

        sel = OptionSelector(["Femenino", "Masculino"])            # botones rectangulares
        sel = OptionSelector(["XS", "S", "M", "L", "XL"], shape="circle")  # botones redondos
        sel.changed.connect(lambda value: ...)
        sel.value()      # -> "S" o None si no hay selección
        sel.set_value("M"); sel.clear()
    """

    changed = pyqtSignal(str)

    def __init__(self, options: Iterable[str], shape: str = "pill",
                 selected: Optional[str] = None, parent=None):
        super().__init__(parent)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons = {}

        radius = 18 if shape == "circle" else 8
        size_css = "min-width: 36px; max-width: 36px; min-height: 36px; max-height: 36px;" if shape == "circle" \
            else "min-height: 32px; padding: 0 10px;"
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: #EFEFEF; color: #111827; border: none;
                border-radius: {radius}px; font-size: 12px; font-weight: 500; {size_css}
            }}
            QPushButton:hover {{ background-color: #E2E2E2; }}
            QPushButton:checked {{ background-color: #F97316; color: #FFFFFF; font-weight: 700; }}
            QPushButton:checked:hover {{ background-color: #EA6A0A; }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        if shape == "circle":
            layout.addStretch()

        for opt in options:
            btn = QPushButton(opt)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if shape != "circle":
                btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.clicked.connect(lambda _c=False, o=opt: self.changed.emit(o))
            self._group.addButton(btn)
            self._buttons[opt] = btn
            layout.addWidget(btn)

        if selected is not None:
            self.set_value(selected)

    def value(self) -> Optional[str]:
        for opt, btn in self._buttons.items():
            if btn.isChecked():
                return opt
        return None

    def set_value(self, option: str) -> None:
        self._buttons[option].setChecked(True)
        self.changed.emit(option)

    def clear(self) -> None:
        self._group.setExclusive(False)
        for btn in self._buttons.values():
            btn.setChecked(False)
        self._group.setExclusive(True)
