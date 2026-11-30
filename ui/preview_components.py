"""Vista previa de la interfaz nueva (no toca la app real).

Ejecutar desde la raíz del repo:
    python -m cawaysoft.ui.preview_components

Usa ui/simulation.py (TEMPORAL) para simular cámara y pipeline con las fotos de imagenes-prueva.
"""
import os
import sys

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QCursor, QDesktopServices
from PyQt6.QtCore import Qt, QUrl

from ..core.reports.pdf_genrator import QualityReportGenerator
from .app_shell import AppShell
# --- SIMULACIÓN: quitar esta línea y las marcadas con "SIMULACIÓN" cuando haya cámara real ---
from .simulation import SimulationEngine


def _pretty(status: str) -> str:
    """APROBADO -> Aprobada, RECHAZADO -> Rechazada (concuerda con "Prenda ...")."""
    s = status.capitalize()
    return s[:-1] + "a" if s.endswith("o") else s


class Preview(AppShell):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Preview de la interfaz")
        self.resize(1300, 780)

        self.sim = SimulationEngine()        # SIMULACIÓN
        self.report_gen = QualityReportGenerator()
        self._counts = [0, 0, 0, 0]          # total, aprobadas, revisión, rechazadas

        self.sidebar.item_selected.connect(lambda k: print("menú ->", k))
        self.inspection.capture_front_clicked.connect(self._take_front)
        self.inspection.capture_back_clicked.connect(self._take_back)
        self.inspection.shoot_clicked.connect(self._shoot)
        self.reports.open_requested.connect(self._open_report)
        self.reports.set_reports(self.report_gen.list_reports())

    @staticmethod
    def _open_report(path: str) -> None:
        if path and os.path.exists(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    # ---- SIMULACIÓN: "tomar foto" = cargar imagenes-prueva/frontal.jpg y posterior.jpg ------
    def _take_front(self) -> None:
        img = self.sim.load_image("front")
        if img is not None:
            self.inspection.set_front_image(img)

    def _take_back(self) -> None:
        img = self.sim.load_image("back")
        if img is not None:
            self.inspection.set_back_image(img)

    # ---- SIMULACIÓN: "disparar" = pipeline real sobre esas fotos ---------------------------
    def _shoot(self) -> None:
        panel = self.inspection.panel
        gender, size = panel.gender(), panel.size()
        self.setCursor(QCursor(Qt.CursorShape.WaitCursor))
        QApplication.processEvents()
        try:
            data = self.sim.analyze(gender, size)
        finally:
            self.unsetCursor()
        if data is None:
            return

        res = data["result"]
        status, color = _pretty(res["estado"]), res["color"]

        # Inspección (panel derecho)
        panel.set_result(status, color, huecos=data["huecos"], corridos=data["corridos"])
        panel.update_measurements(res["detalles"], data["metrics_front"], data["metrics_back"])

        # Defectos: imágenes procesadas SOLO con defectos
        self.defects.set_images(data["defects_front"], data["defects_back"])
        self.defects.set_summary(status, color, huecos=data["huecos"], corridos=data["corridos"])

        # Medidas: imágenes procesadas SOLO con cotas + tabla
        self.measures.set_images(data["measures_front"], data["measures_back"])
        self.measures.set_spec(f"Talla {size} - {gender.lower()}")
        self.measures.set_result(f"Prenda {status.lower()}", color)
        self.measures.set_measurements(res["detalles"], data["metrics_front"], data["metrics_back"])

        # Patrones y colores: aún no hay análisis real, solo se muestra la foto
        self.patterns.set_garment_image(self.sim.frames["front"])

        # Generar reporte PDF automáticamente y actualizar la pestaña "Reportes PDF"
        self.report_gen.generate(data=data, gender=gender, size=size, patterns=None, colors=None)
        self.reports.set_reports(self.report_gen.list_reports())

        # Contadores
        self._counts[0] += 1
        idx = {"APROBADO": 1}.get(res["estado"].upper(), 3 if "RECHAZ" in res["estado"].upper() else 2)
        self._counts[idx] += 1
        self.inspection.set_counts(*self._counts)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Preview()
    w.show()
    sys.exit(app.exec())
