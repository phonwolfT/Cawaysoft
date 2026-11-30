from PyQt6.QtWidgets import QFrame, QVBoxLayout, QLabel


class StatCard(QFrame):
    """Tarjeta de indicador: título pequeño + valor grande, con barra de color a la izquierda.

        card = StatCard("Total", "0", accent="#F97316")
        card.set_value(12)
    """

    def __init__(self, title: str, value="0", accent: str = "#F97316", parent=None):
        super().__init__(parent)
        self.setObjectName("StatCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(2)

        self._lbl_title = QLabel(title)
        self._lbl_title.setStyleSheet("font-size: 11px; color: #4B5563; background: transparent; border: none;")
        self._lbl_value = QLabel(str(value))
        self._lbl_value.setStyleSheet("font-size: 28px; font-weight: 700; color: #111827; background: transparent; border: none;")

        layout.addWidget(self._lbl_title)
        layout.addWidget(self._lbl_value)

        self.set_accent(accent)

    def set_title(self, title: str) -> None:
        self._lbl_title.setText(title)

    def set_value(self, value) -> None:
        self._lbl_value.setText(str(value))

    def set_accent(self, color: str) -> None:
        self.setStyleSheet(f"""
            QFrame#StatCard {{
                background-color: #FFFFFF;
                border: 1px solid #E5E7EB;
                border-left: 4px solid {color};
                border-radius: 14px;
            }}
        """)
