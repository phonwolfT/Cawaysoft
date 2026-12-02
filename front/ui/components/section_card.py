from typing import Optional

from PyQt6.QtWidgets import QFrame, QVBoxLayout, QLabel


class SectionCard(QFrame):
    """Tarjeta blanca con título opcional. El contenido se agrega en ``card.body``.

        card = SectionCard("Configuración de PLC")
        card.body.addWidget(mi_widget)
    """

    def __init__(self, title: Optional[str] = None, parent=None):
        super().__init__(parent)
        self.setObjectName("SectionCard")
        self.setStyleSheet("""
            QFrame#SectionCard { background-color: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 14px; }
            QFrame#SectionCard QLabel { background: transparent; border: none; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 16)
        root.setSpacing(10)

        self._lbl_title = QLabel(title or "")
        self._lbl_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #111827;")
        self._lbl_title.setVisible(bool(title))
        root.addWidget(self._lbl_title)

        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        self.body.setContentsMargins(0, 0, 0, 0)
        root.addLayout(self.body)

    def set_title(self, title: str) -> None:
        self._lbl_title.setText(title)
        self._lbl_title.setVisible(bool(title))
