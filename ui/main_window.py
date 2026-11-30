import os
import time
import torch  # noqa: F401 - Debe importarse antes de PyQt6 en Windows (evita WinError 1114 en c10.dll)
import cv2
import numpy as np
from PyQt6.QtWidgets import QMainWindow, QApplication
from PyQt6.QtGui import QCursor, QDesktopServices
from PyQt6.QtCore import Qt, QUrl

from ..core.vision.homography import HomographyManager
from ..core.vision.measurements import MeasurementEngine
from ..core.ai.pose_detector import PoseDetector
from ..core.ai.defect_detector import DefectDetector
from ..core.data_manager import DataManager
from ..core.reports.pdf_genrator import QualityReportGenerator

from ..hardware.camera.mock_camera import MockCamera
from ..hardware.camera.hik_camera import HikCamera
from ..hardware.plc.mock_plc import MockPLC

from .app_shell import AppShell

_MEASURE_KEYS = [
    "Contorno de Pecho", "Ancho de Cuello",
    "Largo manga izquierda", "Largo manga derecha",
    "Ancho manga izquierda", "Ancho manga derecha",
    "Ancho puño izquierdo", "Ancho puño derecho",
    "Ancho de Cintura", "Ancho de Pretina", "Largo de Cuerpo",
]


def _pretty_status(status: str) -> str:
    """APROBADO -> Aprobada, RECHAZADO -> Rechazada (concuerda con 'Prenda ...')."""
    s = status.capitalize()
    return s[:-1] + "a" if s.endswith("o") else s


class MainWindow(QMainWindow):
    """Ventana Principal Modular de CawaySoft con la nueva interfaz lateral (AppShell)."""

    def __init__(self, base_dir: str):
        super().__init__()
        self.base_dir = base_dir
        self.setWindowTitle("CAWAYSOFT - Sistema Inteligente de Control de Calidad Textil")
        self.resize(1360, 820)
        self.setMinimumSize(1150, 720)

        # 1. Cargar Módulos del Cerebro (Core)
        dim_path = os.path.join(self.base_dir, "assets", "dimensions.csv")
        out_csv = os.path.join(self.base_dir, "output", "medidas_chompa.csv")
        self.data_manager = DataManager(dimensions_csv=dim_path, output_csv=out_csv)
        self.homography = HomographyManager()
        self.report_gen = QualityReportGenerator(os.path.join(self.base_dir, "output", "reports"))

        # Modelos de IA (se cargan bajo demanda o al iniciar)
        self._pose_detector = None
        self._defect_detector = None

        # 2. Controladores de Hardware
        self.camera_mock = MockCamera()
        self.camera_hik = HikCamera()
        self.current_camera = self.camera_mock
        self.plc = MockPLC()

        # =====================================================================
        # SIMULACIÓN (TEMPORAL): Rutas a las fotos de prueba en imagenes-prueva
        # Cuando se conecte la cámara real, reemplazar _take_front / _take_back
        # por la captura de self.current_camera.
        # =====================================================================
        test_dir = os.path.join(self.base_dir, "imagenes-prueva")
        if not os.path.exists(test_dir):
            test_dir = os.path.join(self.base_dir, "imagenes_prueba")
        self.img_frontal_path = os.path.join(test_dir, "frontal.jpg")
        self.img_posterior_path = os.path.join(test_dir, "posterior.jpg")

        self.frame_frontal = None
        self.frame_posterior = None
        self._counts = [0, 0, 0, 0]  # Total, Aprobadas, Revisión, Rechazadas

        # 3. Construir la Interfaz Visual (AppShell)
        self.shell = AppShell()
        self.setCentralWidget(self.shell)

        # 4. Conectar Eventos de todas las pantallas
        self.shell.inspection.capture_front_clicked.connect(self._take_front)
        self.shell.inspection.capture_back_clicked.connect(self._take_back)
        self.shell.inspection.shoot_clicked.connect(self.run_inspection)

        self.shell.reports.open_requested.connect(self._open_report)
        self.shell.reports.set_reports(self.report_gen.list_reports())

        self.shell.settings.camera_source_changed.connect(self._on_camera_source_changed)

    def _ensure_models(self):
        if self._pose_detector is not None and self._defect_detector is not None:
            return
        pose_path = os.path.join(self.base_dir, "models", "best.pt")
        if not os.path.exists(pose_path):
            pose_path = os.path.join(self.base_dir, "..", "best.pt")

        defect_path = os.path.join(self.base_dir, "models", "bestdefect.pt")
        if not os.path.exists(defect_path):
            defect_path = os.path.join(self.base_dir, "..", "bestdefect.pt")

        self._pose_detector = PoseDetector(pose_path)
        self._defect_detector = DefectDetector(defect_path)

    # ---- SIMULACIÓN: tomar foto frontal / posterior desde imagenes-prueva ----
    def _take_front(self):
        if os.path.exists(self.img_frontal_path):
            self.frame_frontal = cv2.imread(self.img_frontal_path)
            if self.frame_frontal is not None:
                self.shell.inspection.set_front_image(self.frame_frontal)
                print(f"📷 [CawaySoft] Foto frontal cargada: {self.img_frontal_path}")

    def _take_back(self):
        if os.path.exists(self.img_posterior_path):
            self.frame_posterior = cv2.imread(self.img_posterior_path)
            if self.frame_posterior is not None:
                self.shell.inspection.set_back_image(self.frame_posterior)
                print(f"📷 [CawaySoft] Foto posterior cargada: {self.img_posterior_path}")

    def _on_camera_source_changed(self, source_text: str):
        if "Hikrobot" in source_text:
            self.current_camera = self.camera_hik
            ok = self.current_camera.open()
            self.shell.settings.set_camera_status("Conectada (Hikrobot)" if ok else "Desconectada")
        else:
            self.current_camera = self.camera_mock
            self.shell.settings.set_camera_status("Modo Simulación")

    @staticmethod
    def _open_report(path: str):
        if path and os.path.exists(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _analyze_face(self, frame: np.ndarray, flipped: bool):
        kpts = self._pose_detector.predict(frame)
        df_h, df_c = self._defect_detector.predict_sahi(frame)
        n_h = len(df_h) if df_h is not None else 0
        n_c = len(df_c) if df_corridos_ok(df_c) else 0
        if kpts is not None and len(kpts) > 0:
            metrics = MeasurementEngine.calculate_metrics(
                self.homography.points_to_cm(kpts),
                is_flipped=flipped,
                conteo_corridos=n_c,
                conteo_huecos=n_h,
            )
        else:
            metrics = self._empty_metrics(n_c, n_h)
        return kpts, df_h, df_c, metrics, n_h, n_c

    def run_inspection(self):
        """Ejecuta el análisis completo (Frontal + Posterior), actualiza vistas y genera el PDF."""
        if self.frame_frontal is None or self.frame_posterior is None:
            return

        panel = self.shell.inspection.panel
        gender = panel.gender() or "Masculino"
        size = panel.size() or "M"

        self.setCursor(QCursor(Qt.CursorShape.WaitCursor))
        QApplication.processEvents()
        try:
            self._ensure_models()
            kf, hf, cf, mf, nhf, ncf = self._analyze_face(self.frame_frontal, flipped=False)
            kp, hp, cp, mp, nhp, ncp = self._analyze_face(self.frame_posterior, flipped=True)
        finally:
            self.unsetCursor()

        total_huecos = nhf + nhp
        total_corridos = ncf + ncp

        metrics_combined = {
            "img_dir1": self.img_frontal_path,
            "img_dir2": self.img_posterior_path,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "Conteo puntos corridos": total_corridos,
            "Conteo huecos": total_huecos,
        }
        for k in _MEASURE_KEYS:
            if k in mf and k in mp:
                metrics_combined[k] = round((mf[k] + mp[k]) / 2, 2)

        eval_result = self.data_manager.evaluate_inspection(metrics_combined, gender, size)
        eval_f = self.data_manager.evaluate_inspection(mf, gender, size)
        eval_p = self.data_manager.evaluate_inspection(mp, gender, size)

        # Incluir las cotas adicionales (puntos 10-11, 12-13, 14-15) para que muestren su medida en cm
        for extra_k in ("Ancho de Cintura", "Ancho de Pretina", "Largo de Cuerpo"):
            if extra_k not in eval_f["detalles"] and extra_k in mf:
                eval_f["detalles"][extra_k] = {"valor": mf[extra_k], "aprobado": True}
            if extra_k not in eval_p["detalles"] and extra_k in mp:
                eval_p["detalles"][extra_k] = {"valor": mp[extra_k], "aprobado": True}
            if extra_k not in eval_result["detalles"] and extra_k in metrics_combined:
                eval_result["detalles"][extra_k] = {"valor": metrics_combined[extra_k], "aprobado": True}

        # Generar imágenes procesadas por separado (Defectos vs Medidas)
        defects_front = MeasurementEngine.draw_defects(self.frame_frontal, hf, cf)
        defects_back = MeasurementEngine.draw_defects(self.frame_posterior, hp, cp)
        measures_front = MeasurementEngine.draw_measurements(self.frame_frontal, kf, eval_f["detalles"], False)
        measures_back = MeasurementEngine.draw_measurements(self.frame_posterior, kp, eval_p["detalles"], True)

        status_pretty = _pretty_status(eval_result["estado"])
        color = eval_result["color"]

        # 1. Actualizar pantalla Inspección
        panel.set_result(status_pretty, color, huecos=total_huecos, corridos=total_corridos)
        panel.update_measurements(eval_result["detalles"], mf, mp)

        self._counts[0] += 1
        idx = {"APROBADO": 1}.get(eval_result["estado"].upper(), 3 if "RECHAZ" in eval_result["estado"].upper() else 2)
        self._counts[idx] += 1
        self.shell.inspection.set_counts(*self._counts)

        # 2. Actualizar pantalla Defectos
        self.shell.defects.set_images(defects_front, defects_back)
        self.shell.defects.set_summary(status_pretty, color, huecos=total_huecos, corridos=total_corridos)

        # 3. Actualizar pantalla Medidas
        self.shell.measures.set_images(measures_front, measures_back)
        self.shell.measures.set_spec(f"Talla {size} - {gender.lower()}")
        self.shell.measures.set_result(f"Prenda {status_pretty.lower()}", color)
        self.shell.measures.set_measurements(eval_result["detalles"], mf, mp)

        # 4. Actualizar pantalla Patrones y colores
        self.shell.patterns.set_garment_image(self.frame_frontal)

        # 5. Generar Reporte PDF y actualizar pestaña Reportes PDF
        report_data = {
            "defects_front": defects_front,
            "defects_back": defects_back,
            "measures_front": measures_front,
            "measures_back": measures_back,
            "result": eval_result,
            "metrics_front": mf,
            "metrics_back": mp,
            "huecos": total_huecos,
            "corridos": total_corridos,
        }
        self.report_gen.generate(data=report_data, gender=gender, size=size, patterns=None, colors=None)
        self.shell.reports.set_reports(self.report_gen.list_reports())

        # 6. Guardar en historial CSV y enviar al PLC
        self.data_manager.save_record(metrics_combined)
        self.plc.send_result(eval_result["estado"] == "APROBADO")
        print(f"✅ [CawaySoft] Inspección finalizada: {eval_result['estado']}")

    @staticmethod
    def _empty_metrics(corridos: int, huecos: int) -> dict:
        d = {k: 0.0 for k in _MEASURE_KEYS}
        d["Conteo puntos corridos"] = corridos
        d["Conteo huecos"] = huecos
        return d

    def closeEvent(self, event):
        if self.current_camera:
            self.current_camera.close()
        if self.plc:
            self.plc.disconnect()
        event.accept()


def df_corridos_ok(df) -> bool:
    return df is not None
