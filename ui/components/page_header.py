from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel


class PageHeader(QWidget):
    """Título grande + subtítulo de cada pantalla.

        PageHeader("Defectos", "Huecos y puntos corridos detectados en cada cara.")
    """

    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        self._lbl_title = QLabel(title)
        self._lbl_title.setStyleSheet("font-size: 20px; font-weight: 700; color: #111827; background: transparent;")
        self._lbl_sub = QLabel(subtitle)
        self._lbl_sub.setStyleSheet("font-size: 12px; color: #4B5563; background: transparent;")
        layout.addWidget(self._lbl_title)
        layout.addWidget(self._lbl_sub)

    def set_title(self, text: str) -> None:
        self._lbl_title.setText(text)

    def set_subtitle(self, text: str) -> None:
        self._lbl_sub.setText(text)
