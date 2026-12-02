from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout
from PyQt6.QtCore import Qt, pyqtSignal

from ..components.page_header import PageHeader
from ..components.stat_card import StatCard
from ..components.capture_card import CaptureCard
from ..components.inspection_side_panel import InspectionSidePanel


class InspectionPage(QWidget):
    """Pantalla "Inspección": contadores, fotos frontal/posterior y panel de disparo.

        page.capture_front_clicked / capture_back_clicked / shoot_clicked
        page.set_front_image(img)   page.set_back_image(img)
        page.set_counts(total, aprobadas, revision, rechazadas)
        page.panel  -> InspectionSidePanel (gender(), size(), set_result(), update_measurements(), ...)
    """

    _SUBTITLE = "Toma la foto frontal y posterior, elige género y talla, y dispara la inspección."

    _SUBTITLE = "Toma la foto frontal y posterior, elige género y talla, y dispara la inspección."

    capture_front_clicked = pyqtSignal()
    capture_back_clicked = pyqtSignal()
    shoot_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)
        self._header = PageHeader("Inspección", self._SUBTITLE)
        root.addWidget(self._header)

        body = QHBoxLayout()
        body.setSpacing(16)

        center = QVBoxLayout()
        center.setSpacing(12)
        stats = QHBoxLayout()
        stats.setSpacing(12)
        self.card_total = StatCard("Total", 0, accent="#F97316")
        self.card_ok = StatCard("Aprobadas", 0, accent="#111111")
        self.card_review = StatCard("Revisión", 0, accent="#F97316")
        self.card_fail = StatCard("Rechazadas", 0, accent="#F97316")
        for c in (self.card_total, self.card_ok, self.card_review, self.card_fail):
            stats.addWidget(c)
        center.addLayout(stats)

        self.card_front = CaptureCard("Cara 1: vista frontal (delantera)", "4096 × 2160",
                                      button_text="Tomar foto frontal",
                                      on_click=self.capture_front_clicked.emit)
        self.card_back = CaptureCard("Cara 2: vista posterior (trasera)", "4096 × 2160",
                                     button_text="Tomar foto posterior",
                                     on_click=self.capture_back_clicked.emit)
        center.addWidget(self.card_front)
        center.addWidget(self.card_back)
        center.addStretch()
        body.addLayout(center, 1)

        self.panel = InspectionSidePanel()
        self.panel.shoot_clicked.connect(self.shoot_clicked.emit)
        side = QWidget()
        side.setFixedWidth(380)
        side_l = QVBoxLayout(side)
        side_l.setContentsMargins(0, 0, 0, 0)
        side_l.addWidget(self.panel)
        body.addWidget(side, 0, Qt.AlignmentFlag.AlignTop)

        root.addLayout(body)

    def _sync_photos(self) -> None:
        self.panel.set_photos(self.card_front.has_image(), self.card_back.has_image())

    def set_front_image(self, img) -> None:
        self.card_front.set_image(img)
        self._sync_photos()

    def set_back_image(self, img) -> None:
        self.card_back.set_image(img)
        self._sync_photos()

    def clear_images(self) -> None:
        self.card_front.clear_image()
        self.card_back.clear_image()
        self._sync_photos()

    def set_counts(self, total: int, ok: int, review: int, fail: int) -> None:
        self.card_total.set_value(total)
        self.card_ok.set_value(ok)
        self.card_review.set_value(review)
        self.card_fail.set_value(fail)

    def set_context(self, empresa: str, lote: str) -> None:
        """Muestra de qué empresa y lote es la inspección en curso."""
        self._header.set_title(f"Inspección · {lote}")
        self._header.set_subtitle(f"{empresa} · {self._SUBTITLE}")

    def set_context(self, empresa: str, lote: str) -> None:
        """Muestra de qué empresa y lote es la inspección en curso."""
        self._header.set_title(f"Inspección · {lote}")
        self._header.set_subtitle(f"{empresa} · {self._SUBTITLE}")
