from PyQt6.QtWidgets import QWidget, QFrame, QVBoxLayout, QLabel
from PyQt6.QtGui import QPainter, QPen, QColor
from PyQt6.QtCore import Qt, QRectF


class StatusRing(QWidget):
    """Anillo grande con "Estado" y su valor ("En espera", "Aprobado", ...).

        ring.set_status("Aprobado", "#10B981")
        ring.set_status("En espera")          # vuelve al gris
    """

    DEFAULT_COLOR = "#DDDDDD"

    def __init__(self, label: str = "Estado", value: str = "En espera", size: int = 124, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._color = QColor(self.DEFAULT_COLOR)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(2)
        self._lbl_label = QLabel(label)
        self._lbl_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_label.setStyleSheet("font-size: 10px; color: #6B7280; background: transparent;")
        self._lbl_value = QLabel(value)
        self._lbl_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_value.setStyleSheet("font-size: 15px; font-weight: 700; color: #111827; background: transparent;")
        layout.addWidget(self._lbl_label)
        layout.addWidget(self._lbl_value)

    def set_status(self, text: str, color: str = None) -> None:
        self._lbl_value.setText(text)
        self._color = QColor(color or self.DEFAULT_COLOR)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = 10
        pen = QPen(self._color, width)
        p.setPen(pen)
        half = width / 2
        p.drawEllipse(QRectF(half, half, self.width() - width, self.height() - width))


class CircleCounter(QFrame):
    """Círculo con un número y una etiqueta pequeña (ej. 0 / Huecos).

        c = CircleCounter("Huecos"); c.set_value(3)
    """

    def __init__(self, label: str, value=0, size: int = 76, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setStyleSheet(f"""
            CircleCounter {{
                background-color: #FFFFFF;
                border: 2px solid #DDDDDD;
                border-radius: {size // 2}px;
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._lbl_value = QLabel(str(value))
        self._lbl_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_value.setStyleSheet("font-size: 18px; font-weight: 700; color: #111827; background: transparent; border: none;")
        self._lbl_label = QLabel(label)
        self._lbl_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_label.setStyleSheet("font-size: 9px; color: #4B5563; background: transparent; border: none;")
        layout.addWidget(self._lbl_value)
        layout.addWidget(self._lbl_label)

    def set_value(self, value) -> None:
        self._lbl_value.setText(str(value))

    def set_label(self, label: str) -> None:
        self._lbl_label.setText(label)
