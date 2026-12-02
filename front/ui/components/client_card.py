from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QLabel, QProgressBar, QPushButton, QSizePolicy


class ClientCard(QFrame):
    """Tarjeta de cliente: avatar con iniciales, nombre, lotes/prendas y barra de aprobación.

        card = ClientCard("Textiles Andinos S.A.", lotes=3, prendas=18, aprobacion=28, rechazadas=7)
        card.clicked.connect(lambda: ...)
        card.set_selected(True)   # borde naranja
    """

    clicked = pyqtSignal()
    edit_clicked = pyqtSignal()
    delete_clicked = pyqtSignal()

    def __init__(self, nombre: str, lotes: int = 0, prendas: int = 0,
                 aprobacion: int = 0, rechazadas: int = 0,
                 accent: str = "#F97316", parent=None):
        super().__init__(parent)
        self.setObjectName("ClientCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._accent = accent
        self._selected = False

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 14)
        root.setSpacing(14)

        # --- Cabecera: avatar + textos ---
        header = QHBoxLayout()
        header.setSpacing(14)

        self._avatar = QLabel(self._iniciales(nombre))
        self._avatar.setFixedSize(48, 48)
        self._avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)

        texts = QVBoxLayout()
        texts.setSpacing(2)
        self._lbl_name = QLabel(nombre)
        self._lbl_name.setStyleSheet(
            "font-size: 14px; font-weight: 700; color: #111827; background: transparent; border: none;")
        self._lbl_sub = QLabel()
        self._lbl_sub.setStyleSheet(
            "font-size: 12px; color: #6B7280; background: transparent; border: none;")
        texts.addStretch()
        texts.addWidget(self._lbl_name)
        texts.addWidget(self._lbl_sub)
        texts.addStretch()

        header.addWidget(self._avatar)
        header.addLayout(texts, 1)

        actions = QVBoxLayout()
        actions.setSpacing(2)
        self._btn_edit = self._link_button("Editar", "#4B5563", "#F97316", self.edit_clicked)
        self._btn_delete = self._link_button("Eliminar", "#9CA3AF", "#DC2626", self.delete_clicked)
        actions.addWidget(self._btn_edit)
        actions.addWidget(self._btn_delete)
        actions.addStretch()
        header.addLayout(actions)
        root.addLayout(header)

        # --- Barra de progreso ---
        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setTextVisible(False)
        self._bar.setFixedHeight(6)
        root.addWidget(self._bar)

        # --- Pie: aprobación / rechazadas ---
        footer = QHBoxLayout()
        self._lbl_aprob = QLabel()
        self._lbl_rech = QLabel()
        for lbl in (self._lbl_aprob, self._lbl_rech):
            lbl.setStyleSheet("font-size: 12px; color: #6B7280; background: transparent; border: none;")
        footer.addWidget(self._lbl_aprob)
        footer.addStretch()
        footer.addWidget(self._lbl_rech)
        root.addLayout(footer)

        self.set_data(nombre, lotes, prendas, aprobacion, rechazadas)
        self._apply_style()

    def _link_button(self, text, color, hover, signal):
        b = QPushButton(text)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFlat(True)
        b.setStyleSheet(f"QPushButton {{ color: {color}; font-size: 11px; border: none; background: transparent; padding: 2px 4px; text-align: right; }} QPushButton:hover {{ color: {hover}; font-weight: 700; }}")
        b.clicked.connect(lambda _c=False: signal.emit())
        return b

    @staticmethod
    def _iniciales(nombre: str) -> str:
        palabras = [p for p in nombre.replace(".", " ").split() if p and p[0].isalpha()]
        return "".join(p[0] for p in palabras[:2]).upper() or "?"

    def set_data(self, nombre: str, lotes: int, prendas: int, aprobacion: int, rechazadas: int) -> None:
        self._lbl_name.setText(nombre)
        self._avatar.setText(self._iniciales(nombre))
        self._lbl_sub.setText(f"{lotes} lotes · {prendas} prendas")
        self._bar.setValue(int(aprobacion))
        self._lbl_aprob.setText(f"Aprobación {int(aprobacion)}%")
        self._lbl_rech.setText(f"{rechazadas} rechazadas")

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        self._apply_style()

    def is_selected(self) -> bool:
        return self._selected

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def _apply_style(self) -> None:
        border = f"1px solid {self._accent}" if self._selected else "1px solid #E5E7EB"
        self.setStyleSheet(f"""
            QFrame#ClientCard {{
                background-color: #FFFFFF;
                border: {border};
                border-radius: 14px;
            }}
            QProgressBar {{
                background-color: #EEEEEE;
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background-color: {self._accent};
                border-radius: 3px;
            }}
        """)
        self._avatar.setStyleSheet(
            f"background-color: {self._accent}; color: white; font-size: 15px; font-weight: 700;"
            " border-radius: 24px; border: none;")

