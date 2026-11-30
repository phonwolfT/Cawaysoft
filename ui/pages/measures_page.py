from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel

from ..components.page_header import PageHeader
from ..components.capture_card import CaptureCard
from ..components.section_card import SectionCard
from ..components.measurements_table import MeasurementsTable


class MeasuresPage(QWidget):
    """Pantalla "Medidas": imagen frontal y posterior SOLO con cotas + tabla de resultados.

        page.set_images(img_f, img_p)          # salida de MeasurementEngine.draw_measurements
        page.set_spec("Talla M - masculino")
        page.set_result("Prenda rechazada", "#F97316")
        page.set_measurements(details, metrics_f, metrics_p)   # igual que MeasurementsTable
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        top = QHBoxLayout()
        top.addWidget(PageHeader("Medidas", "Cotas de la prenda frente a la tolerancia de referencia."))
        top.addStretch()
        self.lbl_result = QLabel("En espera")
        self._style_result("#6B7280")
        top.addWidget(self.lbl_result)
        root.addLayout(top)

        self.card_front = CaptureCard("Vista frontal", "", button_text=None, min_height=440)
        self.card_back = CaptureCard("Vista posterior", "", button_text=None, min_height=440)
        root.addWidget(self.card_front)
        root.addWidget(self.card_back)

        table_card = SectionCard()
        self.table = MeasurementsTable()
        self.table.apply_light_theme()
        self.table.table.setVerticalScrollBarPolicy(self.table.table.verticalScrollBarPolicy().ScrollBarAlwaysOff)
        self.lbl_empty = QLabel("Sin resultados todavía.")
        self.lbl_empty.setStyleSheet("font-size: 11px; color: #4B5563; padding: 18px;")
        table_card.body.addWidget(self.table)
        table_card.body.addWidget(self.lbl_empty)
        self.table.setVisible(False)
        root.addWidget(table_card)
        root.addStretch()

    def _style_result(self, color: str) -> None:
        self.lbl_result.setStyleSheet(
            f"background-color: {color}; color: #FFFFFF; font-size: 11px; font-weight: 700; "
            "border-radius: 8px; padding: 6px 12px;")

    def set_images(self, frontal, posterior) -> None:
        if frontal is not None:
            self.card_front.set_image(frontal, update_resolution=False)
        if posterior is not None:
            self.card_back.set_image(posterior, update_resolution=False)

    def set_spec(self, text: str) -> None:
        """Texto de la esquina de cada tarjeta, ej. "Talla M - masculino"."""
        self.card_front.set_resolution(text)
        self.card_back.set_resolution(text)

    def set_result(self, text: str, color: str = "#6B7280") -> None:
        self.lbl_result.setText(text)
        self._style_result(color)

    def set_measurements(self, details: dict, metrics_frontal: dict = None, metrics_posterior: dict = None) -> None:
        self.table.update_measurements(details, metrics_frontal, metrics_posterior)
        has_rows = bool(details)
        self.table.setVisible(has_rows)
        self.lbl_empty.setVisible(not has_rows)
        if has_rows:
            t = self.table.table
            t.resizeRowsToContents()
            h = t.horizontalHeader().height() + sum(t.rowHeight(i) for i in range(t.rowCount())) + 6
            t.setFixedHeight(h)
            self.table.setFixedHeight(h)

    def clear(self) -> None:
        self.card_front.clear_image()
        self.card_back.clear_image()
        self.set_result("En espera")
        self.set_measurements({})
