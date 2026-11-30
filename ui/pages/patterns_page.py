from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout

from ..components.page_header import PageHeader
from ..components.capture_card import CaptureCard
from ..components.section_card import SectionCard
from ..components.chips_and_palette import ChipList, ColorPalette


class PatternsPage(QWidget):
    """Pantalla "Patrones y colores": prenda analizada, patrones encontrados y colores detectados.

        page.set_garment_image(img, "Vista frontal")
        page.set_patterns(["Rombos andinos - pecho", ...])
        page.set_colors([("Azul marino", "#2B4A7A"), ...])
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)
        root.addWidget(PageHeader("Patrones y colores", "Resultado del análisis visual de la prenda."))

        row = QHBoxLayout()
        row.setSpacing(14)

        self.card_garment = CaptureCard("Prenda analizada", "Vista frontal", button_text=None, min_height=380)
        row.addWidget(self.card_garment, 3)

        right = QVBoxLayout()
        right.setSpacing(14)
        self.card_patterns = SectionCard("Patrones encontrados")
        self.chips = ChipList()
        self.card_patterns.body.addWidget(self.chips)
        self.card_colors = SectionCard("Colores detectados")
        self.palette = ColorPalette()
        self.card_colors.body.addWidget(self.palette)
        right.addWidget(self.card_patterns)
        right.addWidget(self.card_colors)
        right.addStretch()
        row.addLayout(right, 2)

        root.addLayout(row)
        root.addStretch()

    def set_garment_image(self, img, caption: str = "Vista frontal") -> None:
        self.card_garment.set_image(img, update_resolution=False)
        self.card_garment.set_resolution(caption)

    def set_patterns(self, patterns) -> None:
        self.chips.set_items(patterns)

    def set_colors(self, colors) -> None:
        self.palette.set_colors(colors)
