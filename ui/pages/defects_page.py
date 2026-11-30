from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame

from ..components.page_header import PageHeader
from ..components.capture_card import CaptureCard


class _LegendItem(QWidget):
    def __init__(self, color: str, text: str):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(5)
        box = QFrame()
        box.setFixedSize(11, 11)
        box.setStyleSheet(f"background: transparent; border: 2px solid {color}; border-radius: 2px;")
        lbl = QLabel(text)
        lbl.setStyleSheet("font-size: 10px; color: #4B5563; background: transparent;")
        lay.addWidget(box)
        lay.addWidget(lbl)


class DefectsPage(QWidget):
    """Pantalla "Defectos": imagen procesada frontal y posterior (solo defectos) + resumen.

        page.set_images(img_frontal, img_posterior)   # salida de MeasurementEngine.draw_defects
        page.set_summary("Rechazada", "#F97316", huecos=14, corridos=33)
    """

    # Colores reales con los que MeasurementEngine dibuja los defectos
    COLOR_HOLE = "#FF8C00"      # BGR (0,140,255)
    COLOR_STITCH = "#FF0080"    # BGR (255,0,128)

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)
        root.addWidget(PageHeader("Defectos", "Huecos y puntos corridos detectados en cada cara."))

        self.card_front = CaptureCard("Vista frontal", "", button_text=None, min_height=440)
        self.card_back = CaptureCard("Vista posterior", "", button_text=None, min_height=440)
        root.addWidget(self.card_front)
        root.addWidget(self.card_back)

        # Barra resumen
        bar = QFrame()
        bar.setObjectName("SummaryBar")
        bar.setStyleSheet("QFrame#SummaryBar { background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 12px; }"
                          "QFrame#SummaryBar QLabel { background: transparent; border: none; }")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(16, 12, 16, 12)
        bl.setSpacing(18)
        self.lbl_status = QLabel("En espera")
        self.lbl_status.setStyleSheet("font-size: 12px; font-weight: 700; color: #6B7280;")
        self.lbl_holes = QLabel("Huecos: 0")
        self.lbl_stitches = QLabel("Puntos corridos: 0")
        for l in (self.lbl_holes, self.lbl_stitches):
            l.setStyleSheet("font-size: 12px; color: #111827;")
        bl.addWidget(self.lbl_status)
        bl.addWidget(self.lbl_holes)
        bl.addWidget(self.lbl_stitches)
        bl.addStretch()
        bl.addWidget(_LegendItem(self.COLOR_HOLE, "Hueco"))
        bl.addWidget(_LegendItem(self.COLOR_STITCH, "Punto corrido"))
        root.addWidget(bar)
        root.addStretch()

    def set_images(self, frontal, posterior) -> None:
        if frontal is not None:
            self.card_front.set_image(frontal)
        if posterior is not None:
            self.card_back.set_image(posterior)

    def set_summary(self, status: str, color: str = "#6B7280", huecos: int = 0, corridos: int = 0) -> None:
        self.lbl_status.setText(status)
        self.lbl_status.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {color};")
        self.lbl_holes.setText(f"Huecos: {huecos}")
        self.lbl_stitches.setText(f"Puntos corridos: {corridos}")

    def clear(self) -> None:
        self.card_front.clear_image()
        self.card_back.clear_image()
        self.set_summary("En espera")
