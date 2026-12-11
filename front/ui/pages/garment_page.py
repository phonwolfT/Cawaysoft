import os
import cv2
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QStackedWidget
from PyQt6.QtCore import pyqtSignal

from ..components.action_button import ActionButton
from ..components.option_selector import OptionSelector
from .lot_page import status_badge

TABS = ["Defectos", "Medidas", "Patrones y colores", "Reporte PDF"]

_STATUS_COLOR = {
    "Aprobada": "#43A047",
    "Revisión": "#FFB300",
    "Rechazada": "#E53935",
}


def _load_bgr(path: str):
    if path and os.path.exists(path):
        try:
            return cv2.imread(path)
        except Exception:
            return None
    return None


class GarmentPage(QWidget):
    """Detalle de una prenda con 4 pestañas: Defectos, Medidas, Patrones y colores, Reporte PDF.
    Carga los datos reales de la prenda desde SQLite (`repository.get_garment_detail`).
    """

    back_requested = pyqtSignal()

    def __init__(self, defects, measures, patterns, reports, repository=None, parent=None):
        super().__init__(parent)
        self._repo = repository
        self.defects = defects
        self.measures = measures
        self.patterns = patterns
        self.reports = reports

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(12)
        self._btn_back = ActionButton("← Volver al lote", on_click=self.back_requested.emit, variant="secondary")
        top.addWidget(self._btn_back)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        self._title = QLabel("Prenda")
        self._title.setStyleSheet("font-size: 18px; font-weight: 700; color: #111827; background: transparent;")
        self._sub = QLabel("")
        self._sub.setStyleSheet("font-size: 12px; color: #6B7280; background: transparent;")
        titles.addWidget(self._title)
        titles.addWidget(self._sub)
        top.addLayout(titles, 1)
        self._badge_box = QHBoxLayout()
        top.addLayout(self._badge_box)
        root.addLayout(top)

        self.tabs = OptionSelector(TABS, selected=TABS[0])
        self.tabs.setFixedWidth(560)
        self.tabs.changed.connect(self._on_tab)
        root.addWidget(self.tabs)

        self.stack = QStackedWidget()
        for page in (defects, measures, patterns, reports):
            self.stack.addWidget(page)
        root.addWidget(self.stack)
        root.addStretch()

    def set_repository(self, repo) -> None:
        self._repo = repo

    def set_back_label(self, text: str) -> None:
        self._btn_back.setText(text)

    def _on_tab(self, name: str) -> None:
        self.stack.setCurrentIndex(TABS.index(name))

    def show_tab(self, name: str) -> None:
        self.tabs.set_value(name)
        self._on_tab(name)

    def set_garment(self, g: dict) -> None:
        code = g.get("id", "")
        self._title.setText(f"Prenda {code}")
        self._sub.setText(f'{g.get("empresa", "")} · {g.get("lote", "")} · {g.get("genero", "")} · talla {g.get("talla", "")} · {g.get("fecha", "")}')
        while self._badge_box.count():
            item = self._badge_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        estado = g.get("estado", "Aprobada")
        self._badge_box.addWidget(status_badge(estado))

        # Si tenemos repositorio SQLite, poblar las 4 pestañas con los datos propios de esta prenda
        if self._repo is not None and code:
            detail = self._repo.get_garment_detail(code)
            if detail is not None:
                self._populate_tabs_from_record(detail)

        self.show_tab(TABS[0])

    def _populate_tabs_from_record(self, rec) -> None:
        color = rec.color_estado or _STATUS_COLOR.get(rec.estado, "#6B7280")

        # 1. Defectos
        img_df = _load_bgr(rec.img_frontal_defects)
        img_dp = _load_bgr(rec.img_posterior_defects)
        if img_df is not None or img_dp is not None:
            self.defects.set_images(img_df, img_dp)
        else:
            self.defects.clear()
        self.defects.set_summary(rec.estado, color, huecos=rec.huecos, corridos=rec.corridos)

        # 2. Medidas
        img_mf = _load_bgr(rec.img_frontal_measures)
        img_mp = _load_bgr(rec.img_posterior_measures)
        if img_mf is not None or img_mp is not None:
            self.measures.set_images(img_mf, img_mp)
        else:
            self.measures.card_front.clear_image()
            self.measures.card_back.clear_image()
        self.measures.set_spec(f"Talla {rec.talla} - {rec.genero.lower()}")
        self.measures.set_result(f"Prenda {rec.estado.lower()}", color)

        details_dict = {}
        mf_dict = {}
        mp_dict = {}
        for m in rec.medidas:
            info = {"valor": m.promedio, "aprobado": m.aprobado}
            if m.referencia is not None:
                info["referencia"] = m.referencia
                info["tolerancia"] = m.tolerancia or 0.0
                info["diferencia"] = m.diferencia or 0.0
            details_dict[m.parametro] = info
            mf_dict[m.parametro] = m.frontal
            mp_dict[m.parametro] = m.posterior
        self.measures.set_measurements(details_dict, mf_dict, mp_dict)

        # 3. Patrones y colores
        img_orig = _load_bgr(rec.img_frontal_orig)
        if img_orig is None:
            img_orig = img_df
        if img_orig is not None:
            self.patterns.set_garment_image(img_orig, "Vista frontal")
        else:
            self.patterns.card_garment.clear_image()
        self.patterns.set_patterns(rec.patrones)
        self.patterns.set_colors(rec.colores)

        # 4. Reporte PDF de la prenda
        if rec.pdf_path and os.path.exists(rec.pdf_path):
            self.reports.set_reports([{
                "name": os.path.basename(rec.pdf_path),
                "date": rec.fecha_display,
                "path": rec.pdf_path,
            }])
        else:
            self.reports.set_reports([])
