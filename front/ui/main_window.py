import os
import time
from pathlib import Path
from threading import Lock, Thread
import torch  # noqa: F401 - Debe importarse antes de PyQt6 en Windows (evita WinError 1114 en c10.dll)
import cv2
import numpy as np
from PyQt6.QtWidgets import QMainWindow, QApplication, QMessageBox
from PyQt6.QtGui import QCursor, QDesktopServices, QIcon
from PyQt6.QtCore import Qt, QUrl, QThread, pyqtSignal

from ..core.vision.homography import HomographyManager
from ..core.vision.measurements import MeasurementEngine
from ..core.ai.pose_detector import PoseDetector
from ..core.ai.defect_detector import DefectDetector
from ..core.config_store import HardwareConfigStore
from ..core.data_manager import DataManager
from ..core.logger import get_logger
from ..core.reports.pdf_genrator import QualityReportGenerator

from ..hardware.camera.mock_camera import MockCamera
from ..hardware.camera.hik_camera import HikCamera
from ..hardware.plc.mock_plc import MockPLC
from ..hardware.plc.plc_client import PLCClient, PLCWorker

from back.db.connection import DatabaseConnection
from back.db.repository import QualityRepository
from back.db.storage import MediaStorage
from back.qr.generator import QRService, get_report_base_url
from back.qr.local_server import LocalReportServer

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


class _PLCConnectWorker(QThread):
    """Hilo auxiliar para conectar al PLC Siemens sin bloquear la interfaz gráfica."""

    finished_result = pyqtSignal(bool, str)

    def __init__(self, plc_client: PLCClient, ip: str, rack: int, slot: int, parent=None):
        super().__init__(parent)
        self._plc = plc_client
        self._ip = ip
        self._rack = rack
        self._slot = slot

    def run(self):
        ok, msg = self._plc.connect(ip=self._ip, rack=self._rack, slot=self._slot)
        self.finished_result.emit(ok, msg)


class _InspectionWorker(QThread):
    """Ejecuta la inferencia IA, dibujo, guardado de imágenes, PDF y QR fuera del hilo de UI."""

    progress = pyqtSignal(str)
    finished_ok = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(
        self,
        ensure_models_fn,
        analyze_face_fn,
        data_manager,
        media_storage,
        report_gen,
        qr_service,
        frame_frontal: np.ndarray,
        frame_posterior: np.ndarray,
        gender: str,
        size: str,
        empresa: str,
        lote: str,
        pedido: str,
        codigo_prenda: str,
        img_frontal_fallback: str,
        img_posterior_fallback: str,
        parent=None,
    ):
        super().__init__(parent)
        self._ensure_models_fn = ensure_models_fn
        self._analyze_face_fn = analyze_face_fn
        self._data_manager = data_manager
        self._media_storage = media_storage
        self._report_gen = report_gen
        self._qr_service = qr_service
        self._frame_frontal = frame_frontal.copy()
        self._frame_posterior = frame_posterior.copy()
        self._gender = gender
        self._size = size
        self._empresa = empresa
        self._lote = lote
        self._pedido = pedido
        self._codigo_prenda = codigo_prenda
        self._img_frontal_fallback = img_frontal_fallback
        self._img_posterior_fallback = img_posterior_fallback

    def run(self):
        try:
            self.progress.emit("Verificando modelos de IA...")
            pose_det, defect_det = self._ensure_models_fn()
            if pose_det is None or not pose_det.is_loaded() or defect_det is None or not defect_det.is_loaded():
                self.failed.emit(
                    "Los modelos de IA (best.pt / bestdefect.pt) no están disponibles.\n"
                    "Verifica que existan en la carpeta front/models/."
                )
                return

            self.progress.emit("Analizando cara frontal...")
            kf, hf, cf, mf, nhf, ncf = self._analyze_face_fn(self._frame_frontal, flipped=False)
            if kf is None or len(kf) == 0:
                self.failed.emit(
                    "No se detectó la prenda en la foto frontal.\n"
                    "Acomoda la prenda y repite la captura frontal."
                )
                return

            self.progress.emit("Analizando cara posterior...")
            kp, hp, cp, mp, nhp, ncp = self._analyze_face_fn(self._frame_posterior, flipped=True)
            if kp is None or len(kp) == 0:
                self.failed.emit(
                    "No se detectó la prenda en la foto posterior.\n"
                    "Acomoda la prenda y repite la captura posterior."
                )
                return

            total_huecos = nhf + nhp
            total_corridos = ncf + ncp

            metrics_combined = {
                "img_dir1": self._img_frontal_fallback,
                "img_dir2": self._img_posterior_fallback,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "Conteo puntos corridos": total_corridos,
                "Conteo huecos": total_huecos,
            }
            for k in _MEASURE_KEYS:
                vf = mf.get(k)
                vp = mp.get(k)
                if vf is not None and vp is not None:
                    metrics_combined[k] = round((float(vf) + float(vp)) / 2.0, 2)
                elif vf is not None:
                    metrics_combined[k] = round(float(vf), 2)
                elif vp is not None:
                    metrics_combined[k] = round(float(vp), 2)
                else:
                    metrics_combined[k] = None

            eval_result = self._data_manager.evaluate_inspection(metrics_combined, self._gender, self._size)
            eval_f = self._data_manager.evaluate_inspection(mf, self._gender, self._size)
            eval_p = self._data_manager.evaluate_inspection(mp, self._gender, self._size)

            for extra_k in ("Ancho de Cintura", "Ancho de Pretina", "Largo de Cuerpo"):
                if extra_k not in eval_f["detalles"] and extra_k in mf:
                    vf = mf[extra_k]
                    eval_f["detalles"][extra_k] = {"valor": vf, "aprobado": vf is not None, "no_medible": vf is None}
                if extra_k not in eval_p["detalles"] and extra_k in mp:
                    vp = mp[extra_k]
                    eval_p["detalles"][extra_k] = {"valor": vp, "aprobado": vp is not None, "no_medible": vp is None}
                if extra_k not in eval_result["detalles"] and extra_k in metrics_combined:
                    vc = metrics_combined[extra_k]
                    eval_result["detalles"][extra_k] = {"valor": vc, "aprobado": vc is not None, "no_medible": vc is None}

            self.progress.emit("Generando imágenes, reporte PDF y QR...")
            defects_front = MeasurementEngine.draw_defects(self._frame_frontal, hf, cf)
            defects_back = MeasurementEngine.draw_defects(self._frame_posterior, hp, cp)
            measures_front = MeasurementEngine.draw_measurements(self._frame_frontal, kf, eval_f["detalles"], False)
            measures_back = MeasurementEngine.draw_measurements(self._frame_posterior, kp, eval_p["detalles"], True)

            media_paths = self._media_storage.save_garment_bundle(
                empresa=self._empresa,
                lote=self._lote,
                codigo_prenda=self._codigo_prenda,
                frontal_orig=self._frame_frontal,
                posterior_orig=self._frame_posterior,
                frontal_defects=defects_front,
                posterior_defects=defects_back,
                frontal_measures=measures_front,
                posterior_measures=measures_back,
            )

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
            pdf_info = self._report_gen.generate(
                data=report_data,
                gender=self._gender,
                size=self._size,
                patterns=None,
                colors=None,
                output_path=media_paths["pdf_target"],
            )

            qr_png_path, qr_url, qr_serial = self._qr_service.ensure_garment_qr(
                empresa=self._empresa,
                lote=self._lote,
                codigo_prenda=self._codigo_prenda,
                pdf_path=pdf_info["path"],
            )
            qr_bytes = Path(qr_png_path).read_bytes() if qr_png_path and os.path.exists(qr_png_path) else None

            self.finished_ok.emit({
                "empresa": self._empresa,
                "lote": self._lote,
                "pedido": self._pedido,
                "codigo_prenda": self._codigo_prenda,
                "gender": self._gender,
                "size": self._size,
                "total_huecos": total_huecos,
                "total_corridos": total_corridos,
                "eval_result": eval_result,
                "metrics_combined": metrics_combined,
                "mf": mf,
                "mp": mp,
                "defects_front": defects_front,
                "defects_back": defects_back,
                "measures_front": measures_front,
                "measures_back": measures_back,
                "frame_frontal": self._frame_frontal,
                "media_paths": media_paths,
                "pdf_info": pdf_info,
                "qr_png_path": qr_png_path,
                "qr_url": qr_url,
                "qr_serial": qr_serial,
                "qr_bytes": qr_bytes,
            })
        except Exception as e:
            get_logger("inspection_worker").exception("Error en hilo de inspección")
            self.failed.emit(f"Error durante la inspección:\n{e}")


class MainWindow(QMainWindow):
    """Ventana Principal Modular de CawaySoft conectada al backend SQLite (back/db)."""

    def __init__(self, base_dir: str):
        super().__init__()
        self.base_dir = base_dir
        self._logger = get_logger("main_window")
        self.config_store = HardwareConfigStore(os.path.join(self.base_dir, "output", "hardware_config.json"))
        self.setWindowTitle("Sistema robótico de control de calidad")
        self._apply_window_logo()
        self.resize(1360, 820)
        self.setMinimumSize(1150, 720)

        # 0. Inicializar Backend SQLite, Almacenamiento y Servidor Local de Reportes QR
        self.db_conn = DatabaseConnection()
        self.repository = QualityRepository(self.db_conn)
        self.media_storage = MediaStorage()
        self.qr_service = QRService(self.media_storage.root_dir)
        self.qr_server = LocalReportServer(self.repository)
        self.qr_server.start()
        print(f"🌐 [QR Local Server] Activo en: {get_report_base_url()}/prenda/<SERIAL>")

        # 1. Cargar Módulos del Cerebro (Core)
        dim_path = os.path.join(self.base_dir, "assets", "dimensions.csv")
        out_csv = os.path.join(self.base_dir, "output", "medidas_chompa.csv")
        self.data_manager = DataManager(dimensions_csv=dim_path, output_csv=out_csv)
        self.homography = HomographyManager()
        self.report_gen = QualityReportGenerator(os.path.join(self.base_dir, "output", "reports"))

        # Modelos de IA (se precargan en segundo plano para respuesta inmediata)
        self._pose_detector = None
        self._defect_detector = None
        self._models_lock = Lock()

        # 2. Controladores de Hardware
        self.camera_mock = MockCamera()
        self.camera_hik = HikCamera()
        self.current_camera = self.camera_mock
        self.plc_mock = MockPLC()
        self.plc_real = PLCClient()
        self.plc = self.plc_mock
        self._plc_worker = None
        self._plc_monitor_thread = None
        self._plc_monitor_worker = None
        self.captura_final = False
        self.voltear_imagen = False
        self.flg_ciclo_cama = False
        self._inspection_worker = None
        self._inspecting = False

        # Rutas de imágenes de prueba para el modo Simulación
        test_dir = os.path.join(self.base_dir, "imagenes-prueva")
        if not os.path.exists(test_dir):
            test_dir = os.path.join(self.base_dir, "imagenes_prueba")
        self.img_frontal_path = os.path.join(test_dir, "frontal.jpg")
        self.img_posterior_path = os.path.join(test_dir, "posterior.jpg")

        self.frame_frontal = None
        self.frame_posterior = None

        # 3. Construir la Interfaz Visual (AppShell) inyectando el repositorio SQLite
        self.shell = AppShell(repository=self.repository)
        self.setCentralWidget(self.shell)

        # 4. Conectar Eventos de todas las pantallas
        self.shell.inspection.capture_front_clicked.connect(self._take_front)
        self.shell.inspection.capture_back_clicked.connect(self._take_back)
        self.shell.inspection.shoot_clicked.connect(self.run_inspection)
        self.shell.inspection.inspection_reset.connect(self._on_inspection_reset)

        self.shell.reports.open_requested.connect(self._open_report)
        self.shell.reports.set_reports(self.report_gen.list_reports())

        # Configuración de Cámara y PLC
        self.shell.settings.camera_source_changed.connect(self._on_camera_source_changed)
        self.shell.settings.find_cameras_clicked.connect(self._on_find_cameras)
        self.shell.settings.connect_camera_clicked.connect(self._on_connect_camera)
        self.shell.settings.disconnect_camera_clicked.connect(self._on_disconnect_camera)
        self.shell.settings.capture_mode_changed.connect(self._on_capture_mode_changed)
        self.shell.settings.get_params_clicked.connect(self._on_get_camera_params)
        self.shell.settings.set_params_clicked.connect(self._on_set_camera_params)
        self.shell.settings.plc_connect_clicked.connect(self._on_plc_connect)
        self.shell.settings.plc_disconnect_clicked.connect(self._on_plc_disconnect)

        # Restaurar configuración persistida de cámara y PLC
        self._load_saved_hardware_config()
        self._sync_hardware_badges()

        # 5. Precargar modelos de IA en un hilo en segundo plano para no demorar el primer disparo
        Thread(target=self._ensure_models, name="AIModelPreloader", daemon=True).start()

    def _apply_window_logo(self) -> None:
        """Carga el logo de la ventana desde assets/logo.png (.ico/.svg) o assets/icons/logo.svg."""
        candidates = [
            os.path.join(self.base_dir, "assets", "icons", "logo.png"),
        ]
        for path in candidates:
            if os.path.exists(path):
                icon = QIcon(path)
                self.setWindowIcon(icon)
                app = QApplication.instance()
                if app is not None:
                    app.setWindowIcon(icon)
                break

    def _ensure_models(self):
        with self._models_lock:
            if self._pose_detector is not None and self._defect_detector is not None:
                return self._pose_detector, self._defect_detector
            pose_path = os.path.join(self.base_dir, "models", "best.pt")
            if not os.path.exists(pose_path):
                pose_path = os.path.join(self.base_dir, "..", "best.pt")

            defect_path = os.path.join(self.base_dir, "models", "bestdefect.pt")
            if not os.path.exists(defect_path):
                defect_path = os.path.join(self.base_dir, "..", "bestdefect.pt")

            self._pose_detector = PoseDetector(pose_path)
            self._defect_detector = DefectDetector(defect_path)
            return self._pose_detector, self._defect_detector

    def _load_saved_hardware_config(self) -> None:
        cfg = self.config_store.load()
        s = self.shell.settings
        s.set_camera_params(
            exposicion=cfg["exposicion"],
            ganancia=cfg["ganancia"],
            gamma=cfg["gamma"],
        )
        s.edit_ip.setText(str(cfg["plc_ip"]))
        s.edit_rack.setText(str(cfg["plc_rack"]))
        s.edit_slot.setText(str(cfg["plc_slot"]))

        mode = cfg["capture_mode"]
        if mode in s.CAPTURE_MODES:
            s.capture_mode.blockSignals(True)
            s.capture_mode.set_value(mode)
            s.capture_mode.blockSignals(False)
        self.camera_mock.capture_mode = mode
        self.camera_hik.capture_mode = mode
        self.camera_hik.exposure_time = float(cfg["exposicion"])
        self.camera_hik.gain = float(cfg["ganancia"])
        self.camera_hik.gamma = float(cfg["gamma"])

        src = cfg["camera_source"]
        if src in s.SOURCES:
            s.source.blockSignals(True)
            s.source.set_value(src)
            s.source.blockSignals(False)

        if "Hikrobot" in src:
            self.current_camera = self.camera_hik
            self.plc = self.plc_real
            self._on_find_cameras()
            s.set_plc_status("Desconectado", ok=None)
        else:
            self.current_camera = self.camera_mock
            self.plc = self.plc_mock
            s.set_cameras(self.camera_mock.list_devices())
            s.set_camera_status("Modo Simulación", ok=True)
            s.set_plc_status("Desconectado (Simulación activa)", ok=None)

    def _sync_hardware_badges(self) -> None:
        is_sim = self._is_simulation()
        if is_sim:
            cam_ok = True
            cam_txt = "Simulación"
        elif self.camera_hik.is_connected:
            cam_ok = True
            cam_txt = "Cámara Hikrobot conectada"
        else:
            cam_ok = False
            cam_txt = "Cámara Hikrobot desconectada"

        if self.plc_real.is_connected:
            plc_ok = True
            plc_txt = f"PLC conectado ({self.plc_real.ip})"
        elif is_sim:
            plc_ok = False
            plc_txt = "PLC: Simulación"
        else:
            plc_ok = False
            plc_txt = "PLC desconectado"

        self.shell.inspection.set_hardware_status(is_sim, cam_ok, cam_txt, plc_ok, plc_txt)

    def _on_inspection_reset(self):
        self.frame_frontal = None
        self.frame_posterior = None
        self.flg_ciclo_cama = False
        self.captura_final = False
        self.voltear_imagen = False

    def _is_simulation(self) -> bool:
        return self.current_camera is self.camera_mock

    def _capture_from_real_camera(self, face_label: str):
        if not self.camera_hik.is_connected:
            QMessageBox.warning(
                self,
                "Cámara Hikrobot desconectada",
                f"No se puede tomar la foto {face_label} porque la cámara Hikrobot no está conectada.\n\n"
                "Ve a Configuración → Encontrar → Conectar.",
            )
            return None

        self.setCursor(QCursor(Qt.CursorShape.WaitCursor))
        QApplication.processEvents()
        try:
            frame = self.camera_hik.grab_frame(timeout_ms=3000)
        finally:
            self.unsetCursor()

        if frame is None:
            err = self.camera_hik.last_error or "No se recibió imagen de la cámara Hikrobot."
            QMessageBox.warning(self, "Error de captura", f"Error tomando foto {face_label}:\n{err}")
            return None
        return frame

    # ---- Captura de foto frontal / posterior (Simulación o Cámara Hikrobot) ----
    def _take_front(self):
        if self._inspecting or self.flg_ciclo_cama:
            return

        frame = None
        if self._is_simulation():
            if os.path.exists(self.img_frontal_path):
                frame = cv2.imread(self.img_frontal_path)
                if frame is not None:
                    print(f"📷 [CawaySoft] Foto frontal cargada (Simulación): {self.img_frontal_path}")
            else:
                QMessageBox.warning(
                    self, "Imagen no encontrada", f"No existe la imagen de prueba:\n{self.img_frontal_path}"
                )
                return
        else:
            frame = self._capture_from_real_camera("frontal")
            if frame is not None:
                print(f"📷 [CawaySoft] Foto frontal capturada desde Hikrobot ({frame.shape[1]}x{frame.shape[0]})")

        if frame is None:
            return

        self.frame_frontal = frame
        self.shell.inspection.set_front_image(self.frame_frontal)

        # Si el PLC LOGO! real está conectado, tras guardar la 1.ª foto ordenar volteo de cama (VM0.1 = True)
        if self.plc_real.is_connected:
            self.captura_final = False
            self._notificar_plc_tras_disparo()

    def _take_back(self, from_plc: bool = False):
        if self._inspecting:
            return

        frame = None
        if self._is_simulation():
            if os.path.exists(self.img_posterior_path):
                frame = cv2.imread(self.img_posterior_path)
                if frame is not None:
                    print(f"📷 [CawaySoft] Foto posterior cargada (Simulación): {self.img_posterior_path}")
            else:
                QMessageBox.warning(
                    self, "Imagen no encontrada", f"No existe la imagen de prueba:\n{self.img_posterior_path}"
                )
        else:
            frame = self._capture_from_real_camera("posterior")
            if frame is not None:
                print(f"📷 [CawaySoft] Foto posterior capturada desde Hikrobot ({frame.shape[1]}x{frame.shape[0]})")

        if frame is None:
            self.flg_ciclo_cama = False
            self.captura_final = False
            self.voltear_imagen = False
            self.shell.inspection.set_busy(False)
            return

        # En la 2.ª foto tras el volteo de cama (VM0.2), rotar la imagen 180° y resetear el flag
        if self.voltear_imagen:
            frame = cv2.flip(frame, -1)
            self.voltear_imagen = False

        self.frame_posterior = frame
        self.shell.inspection.set_back_image(self.frame_posterior)

        # Si el PLC está conectado y cerramos el ciclo tras VM0.2, enviar fin de ciclo (VM0.3 = True)
        if self.plc_real.is_connected and (from_plc or self.captura_final):
            self.captura_final = True
            self._notificar_plc_tras_disparo()

        self.flg_ciclo_cama = False
        self.shell.inspection.set_busy(False)

        # Si llegó del ciclo automático del PLC y ya están elegidos género/talla, disparar análisis automático
        if from_plc and self.frame_frontal is not None and self.shell.inspection.panel.is_ready():
            self.run_inspection()

    # ---- Configuración de Cámara ----
    def _on_camera_source_changed(self, source_text: str):
        want_hik = "Hikrobot" in source_text
        if want_hik == (self.current_camera is self.camera_hik):
            return

        if self.current_camera and self.current_camera.is_connected:
            self.current_camera.close()

        if want_hik:
            self.current_camera = self.camera_hik
            self.camera_hik.capture_mode = self.shell.settings.current_capture_mode()
            self._on_find_cameras()
            if not self.plc_real.is_connected:
                self.plc = self.plc_real
                self.shell.settings.set_plc_status("Desconectado", ok=None)
        else:
            self.current_camera = self.camera_mock
            self.camera_mock.capture_mode = self.shell.settings.current_capture_mode()
            self.shell.settings.set_cameras(self.camera_mock.list_devices())
            self.shell.settings.set_camera_status("Modo Simulación", ok=True)
            if not self.plc_real.is_connected:
                self.plc = self.plc_mock
                self.shell.settings.set_plc_status("Desconectado (Simulación activa)", ok=None)

        self.config_store.save({"camera_source": source_text})
        self._sync_hardware_badges()

    def _on_find_cameras(self):
        devices = self.current_camera.list_devices()
        self.shell.settings.set_cameras(devices)
        if devices:
            if self.current_camera.is_connected:
                self.shell.settings.set_camera_status(f"Conectada ({len(devices)} detectada(s))", ok=True)
            elif self._is_simulation():
                self.shell.settings.set_camera_status("Modo Simulación", ok=True)
            else:
                self.shell.settings.set_camera_status(
                    f"{len(devices)} cámara(s) encontrada(s) · Lista para conectar", ok=None
                )
        else:
            err = self.current_camera.last_error or "Ninguna cámara encontrada"
            self.shell.settings.set_camera_status(err, ok=False)

    def _on_connect_camera(self):
        idx = self.shell.settings.selected_camera_index()
        if idx < 0:
            devices = self.current_camera.list_devices()
            self.shell.settings.set_cameras(devices)
            idx = self.shell.settings.selected_camera_index()
            if idx < 0:
                err = self.current_camera.last_error or "Ninguna cámara disponible para conectar"
                self.shell.settings.set_camera_status(err, ok=False)
                return

        self.current_camera.capture_mode = self.shell.settings.current_capture_mode()
        ok = self.current_camera.open(idx)
        if ok:
            cam_name = self.shell.settings.combo_cameras.currentText() or f"Cámara #{idx}"
            self.shell.settings.set_camera_status(f"Conectada ({cam_name})", ok=True)
            self._on_get_camera_params(update_status=False)
        else:
            err = self.current_camera.last_error or "No se pudo conectar la cámara"
            self.shell.settings.set_camera_status(err, ok=False)
        self._sync_hardware_badges()

    def _on_disconnect_camera(self):
        self.current_camera.close()
        self.shell.settings.set_camera_status("Desconectada", ok=None)
        self._sync_hardware_badges()

    def _on_capture_mode_changed(self, mode: str):
        ok, msg = self.current_camera.set_capture_mode(mode)
        self.config_store.save({"capture_mode": mode})
        if self.current_camera.is_connected:
            self.shell.settings.set_camera_status(msg, ok=ok)
        elif self._is_simulation():
            self.shell.settings.set_camera_status(f"Modo Simulación · {mode}", ok=True)
        else:
            self.shell.settings.set_camera_status(f"Desconectada · Modo seleccionado: {mode}", ok=None)

    def _on_get_camera_params(self, update_status: bool = True):
        ok, params, msg = self.current_camera.get_parameters()
        if ok:
            self.shell.settings.set_camera_params(
                exposicion=params.get("exposicion"),
                ganancia=params.get("ganancia"),
                gamma=params.get("gamma"),
            )
            if update_status:
                self.shell.settings.set_camera_status(msg, ok=True)
        elif update_status:
            self.shell.settings.set_camera_status(msg, ok=False)

    def _on_set_camera_params(self):
        raw = self.shell.settings.camera_params()
        try:
            exp = float(raw["exposicion"].replace(",", "."))
            gain = float(raw["ganancia"].replace(",", "."))
            gamma = float(raw["gamma"].replace(",", "."))
        except ValueError:
            self.shell.settings.set_camera_status(
                "Valores inválidos: Exposición, Ganancia y Gamma deben ser numéricos", ok=False
            )
            return

        if exp <= 0 or gain < 0 or gamma <= 0:
            self.shell.settings.set_camera_status(
                "Valores fuera de rango (Exposición > 0, Ganancia ≥ 0, Gamma > 0)", ok=False
            )
            return

        ok, msg = self.current_camera.set_parameters(exp, gain, gamma)
        self.config_store.save({"exposicion": exp, "ganancia": gain, "gamma": gamma})
        self.shell.settings.set_camera_status(msg, ok=ok)

    # ---- Configuración de PLC ----
    def _on_plc_connect(self):
        if self._plc_worker is not None and self._plc_worker.isRunning():
            return

        cfg = self.shell.settings.plc_settings()
        ip = cfg["ip"]
        if not ip:
            self.shell.settings.set_plc_status("Ingresa una dirección IP válida", ok=False)
            return
        try:
            rack = int(cfg["rack"])
            slot = int(cfg["slot"])
        except ValueError:
            self.shell.settings.set_plc_status("Rack y Slot deben ser números enteros", ok=False)
            return

        self.config_store.save({"plc_ip": ip, "plc_rack": rack, "plc_slot": slot})
        self.shell.settings.set_plc_busy(True)
        self.shell.settings.set_plc_status(f"Conectando a {ip} (R{rack}/S{slot})...", ok=None)

        self._plc_worker = _PLCConnectWorker(self.plc_real, ip, rack, slot, parent=self)
        self._plc_worker.finished_result.connect(self._on_plc_connect_done)
        self._plc_worker.start()

    def _start_plc_monitor(self):
        """Arranca el hilo PLCWorker que monitorea flancos 0 -> 1 en Byte 0 (VM0.0-VM0.3) cada 100 ms."""
        self._stop_plc_monitor()
        self._plc_monitor_thread = QThread(self)
        self._plc_monitor_worker = PLCWorker(self.plc_real, poll_interval=0.1)
        self._plc_monitor_worker.moveToThread(self._plc_monitor_thread)
        self._plc_monitor_worker.senal_disparo.connect(self._lecturas_plc)
        self._plc_monitor_thread.started.connect(self._plc_monitor_worker.run)
        self._plc_monitor_thread.start()
        self._logger.info("Monitoreo PLC LOGO! (VM0.0-VM0.3) iniciado cada 100 ms")

    def _stop_plc_monitor(self):
        """Detiene de forma limpia el hilo de monitoreo PLCWorker."""
        if self._plc_monitor_worker is not None:
            self._plc_monitor_worker.stop()
        if self._plc_monitor_thread is not None:
            if self._plc_monitor_thread.isRunning():
                self._plc_monitor_thread.quit()
                self._plc_monitor_thread.wait(1500)
            try:
                self._plc_monitor_thread.started.disconnect()
            except TypeError:
                pass
        self._plc_monitor_worker = None
        self._plc_monitor_thread = None

    def _lecturas_plc(self, value: str):
        """Maneja los flancos de subida entrantes del PLC Siemens LOGO! (VM0.0 - VM0.3)."""
        if not self.plc_real or not self.plc_real.is_connected:
            return
        self._logger.info("Señal PLC recibida: %s", value)
        print(f"📡 [PLC LOGO!] Señal recibida: {value}")

        if value == "VM0.0":  # Inicio / Foto 1 (Frontal)
            self.plc_real.write_vm_bool(0, 0, False)
            if self._inspecting or self.flg_ciclo_cama:
                return
            # Si había una prenda ya terminada en pantalla, limpiar antes de tomar la nueva
            if self.shell.inspection._last_garment is not None or self.shell.inspection.panel._has_result:
                self.shell.inspection.reset_inspection(clear_spec=False)
            self._take_front()
        elif value == "VM0.1":  # Confirmación cambio de cama -> bajar pulso a False
            self.plc_real.write_vm_bool(0, 1, False)
            if self.flg_ciclo_cama:
                self.shell.inspection.set_busy(
                    True,
                    "Volteando cama en PLC... esperando señal VM0.2",
                    button_text="Volteando cama...",
                )
        elif value == "VM0.2":  # Cama volteada -> Foto 2 (Posterior) rotada 180°
            self.flg_ciclo_cama = False
            self.captura_final = True
            self.voltear_imagen = True
            self._take_back(from_plc=True)
        elif value == "VM0.3":  # Fin de ciclo -> bajar pulso a False
            self.plc_real.write_vm_bool(0, 3, False)

    def _notificar_plc_tras_disparo(self):
        """Envía al PLC LOGO! la señal correspondiente a la fase del ciclo (VM0.1 o VM0.3)."""
        if not self.plc_real or not self.plc_real.is_connected:
            return
        if not self.captura_final:
            # Después de Foto 1 -> pedir al PLC que voltee la prenda (VM0.1 = True)
            self.flg_ciclo_cama = True
            self.shell.inspection.set_busy(
                True,
                "Volteando cama en PLC... esperando señal VM0.2",
                button_text="Volteando cama...",
            )
            ok, msg = self.plc_real.write_vm_bool(0, 1, True)
            self._logger.info("Orden volteo cama VM0.1=True -> %s (%s)", ok, msg)
            if not ok:
                self.flg_ciclo_cama = False
                self.shell.inspection.set_busy(False)
                QMessageBox.warning(self, "Error PLC", f"No se pudo ordenar el volteo de cama (VM0.1):\n{msg}")
        else:
            # Después de Foto 2 -> avisar fin de ciclo (VM0.3 = True)
            ok, msg = self.plc_real.write_vm_bool(0, 3, True)
            self._logger.info("Orden fin de ciclo VM0.3=True -> %s (%s)", ok, msg)
            self.captura_final = False
            if not ok:
                QMessageBox.warning(self, "Error PLC", f"No se pudo enviar fin de ciclo (VM0.3):\n{msg}")

    def _on_plc_connect_done(self, ok: bool, msg: str):
        self.shell.settings.set_plc_busy(False)
        if ok:
            self.plc = self.plc_real
            self._start_plc_monitor()
            self.shell.settings.set_plc_status(f"{msg} · Monitoreo activo", ok=True)
        else:
            self.shell.settings.set_plc_status(msg, ok=False)
        self._sync_hardware_badges()

    def _on_plc_disconnect(self):
        self._stop_plc_monitor()
        self.plc_real.disconnect()
        if self.flg_ciclo_cama:
            self.flg_ciclo_cama = False
            self.captura_final = False
            self.voltear_imagen = False
            self.shell.inspection.set_busy(False)
        if self._is_simulation():
            self.plc = self.plc_mock
            self.shell.settings.set_plc_status("Desconectado (Simulación activa)", ok=None)
        else:
            self.plc = self.plc_real
            self.shell.settings.set_plc_status("Desconectado", ok=None)
        self._sync_hardware_badges()

    @staticmethod
    def _open_report(path: str):
        if path and os.path.exists(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _analyze_face(self, frame: np.ndarray, flipped: bool):
        t0 = time.perf_counter()
        kpts = self._pose_detector.predict(frame)
        t_pose = time.perf_counter() - t0
        roi = self._pose_detector.last_roi()
        t1 = time.perf_counter()
        df_h, df_c = self._defect_detector.predict_sahi(frame, roi=roi)
        t_def = time.perf_counter() - t1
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
        elapsed = time.perf_counter() - t0
        face_lbl = "Posterior" if flipped else "Frontal"
        print(
            f"⚡ [AI] Cara {face_lbl} analizada en {elapsed:.2f} s "
            f"(Pose: {t_pose:.2f}s, Defectos: {t_def:.2f}s, {self._pose_detector.device})"
        )
        return kpts, df_h, df_c, metrics, n_h, n_c

    def run_inspection(self):
        """Lanza el ciclo automático con PLC (si faltan fotos) o el análisis completo en segundo plano."""
        if self._inspecting or self.flg_ciclo_cama:
            return

        # Con PLC conectado, un solo clic en 'Disparar inspección' inicia el ciclo completo:
        # Foto frontal -> volteo PLC (VM0.1) -> espera VM0.2 -> foto posterior 180° + VM0.3 -> análisis IA.
        if self.plc_real.is_connected and (self.frame_frontal is None or self.frame_posterior is None):
            self._take_front()
            return

        if self.frame_frontal is None or self.frame_posterior is None:
            return

        panel = self.shell.inspection.panel
        gender = panel.gender() or "Masculino"
        size = panel.size() or "M"
        empresa = self.shell.current_empresa or "Textiles Andinos S.A."
        lote = self.shell.current_lote or "Lote 06"
        pedido = self.shell.current_oc or ""
        codigo_prenda = self.repository.next_garment_code()

        self._inspecting = True
        self.shell.inspection.set_busy(True, "Preparando análisis...")

        self._inspection_worker = _InspectionWorker(
            ensure_models_fn=self._ensure_models,
            analyze_face_fn=self._analyze_face,
            data_manager=self.data_manager,
            media_storage=self.media_storage,
            report_gen=self.report_gen,
            qr_service=self.qr_service,
            frame_frontal=self.frame_frontal,
            frame_posterior=self.frame_posterior,
            gender=gender,
            size=size,
            empresa=empresa,
            lote=lote,
            pedido=pedido,
            codigo_prenda=codigo_prenda,
            img_frontal_fallback=self.img_frontal_path,
            img_posterior_fallback=self.img_posterior_path,
            parent=self,
        )
        self._inspection_worker.progress.connect(
            lambda msg: self.shell.inspection.set_busy(True, msg)
        )
        self._inspection_worker.finished_ok.connect(self._on_inspection_finished)
        self._inspection_worker.failed.connect(self._on_inspection_failed)
        self._inspection_worker.start()

    def _on_inspection_finished(self, payload: dict):
        try:
            eval_result = payload["eval_result"]
            status_pretty = _pretty_status(eval_result["estado"])
            color = eval_result["color"]
            mf = payload["mf"]
            mp = payload["mp"]
            total_huecos = payload["total_huecos"]
            total_corridos = payload["total_corridos"]
            media_paths = payload["media_paths"]
            pdf_info = payload["pdf_info"]

            # 1. Registrar la prenda, sus imágenes, PDF, QR y medidas en SQLite
            garment_record = self.repository.record_inspection(
                company_name=payload["empresa"],
                lot_code=payload["lote"],
                pedido=payload["pedido"],
                codigo_prenda=payload["codigo_prenda"],
                genero=payload["gender"],
                talla=payload["size"],
                huecos=total_huecos,
                corridos=total_corridos,
                estado=status_pretty,
                color_estado=color,
                media_paths=media_paths,
                pdf_path=pdf_info["path"],
                qr_serial=payload["qr_serial"],
                qr_url=payload["qr_url"],
                qr_path=payload["qr_png_path"],
                qr_image=payload["qr_bytes"],
                detalles_medidas=eval_result["detalles"],
                metrics_frontal=mf,
                metrics_posterior=mp,
            )

            # 2. Actualizar pantalla Inspección y contadores reales del lote desde SQLite
            self._inspecting = False
            self.shell.inspection.set_busy(False)
            panel = self.shell.inspection.panel
            panel.set_result(status_pretty, color, huecos=total_huecos, corridos=total_corridos)
            panel.update_measurements(eval_result["detalles"], mf, mp)
            self.shell.inspection.set_last_garment(garment_record.as_dict())
            self.shell.refresh_all_views()

            # 3. Actualizar pantallas Defectos, Medidas, Patrones y Reportes
            self.shell.defects.set_images(payload["defects_front"], payload["defects_back"])
            self.shell.defects.set_summary(status_pretty, color, huecos=total_huecos, corridos=total_corridos)

            self.shell.measures.set_images(payload["measures_front"], payload["measures_back"])
            self.shell.measures.set_spec(f"Talla {payload['size']} - {payload['gender'].lower()}")
            self.shell.measures.set_result(f"Prenda {status_pretty.lower()}", color)
            self.shell.measures.set_measurements(eval_result["detalles"], mf, mp)

            self.shell.patterns.set_garment_image(payload["frame_frontal"])
            self.shell.reports.set_reports([pdf_info])

            # 4. Guardar historial CSV legado y enviar señal al PLC
            metrics_combined = payload["metrics_combined"]
            metrics_combined["img_dir1"] = media_paths.get("img_frontal_orig", self.img_frontal_path)
            metrics_combined["img_dir2"] = media_paths.get("img_posterior_orig", self.img_posterior_path)
            self.data_manager.save_record(metrics_combined)

            approved = eval_result["estado"] == "APROBADO"
            if self.plc_real.is_connected:
                sent = self.plc_real.send_result(approved)
                if not sent:
                    self._logger.warning("Fallo al escribir resultado al PLC %s", self.plc_real.ip)
                    QMessageBox.warning(
                        self,
                        "Aviso de PLC",
                        f"La prenda {garment_record.codigo} se guardó, pero falló el envío al PLC ({self.plc_real.ip}).",
                    )
            elif self._is_simulation():
                self.plc_mock.send_result(approved)
            else:
                self._logger.warning("PLC real desconectado; resultado de %s no enviado", garment_record.codigo)
                print("⚠️ [PLC] PLC real no conectado; resultado no enviado al PLC.")

            self._sync_hardware_badges()
            self._logger.info("Inspección guardada en SQLite (%s): %s", garment_record.codigo, eval_result["estado"])
            print(f"✅ [CawaySoft] Inspección guardada en SQLite ({garment_record.codigo}): {eval_result['estado']}")
        except Exception as e:
            self._inspecting = False
            self.shell.inspection.set_busy(False)
            self._logger.exception("Error guardando resultado de inspección")
            QMessageBox.critical(
                self,
                "Error al guardar inspección",
                f"El análisis terminó pero ocurrió un error al guardar los datos:\n{e}",
            )

    def _on_inspection_failed(self, err_msg: str):
        self._inspecting = False
        self.shell.inspection.set_busy(False)
        self._logger.warning("Inspección no completada: %s", err_msg)
        QMessageBox.warning(self, "Inspección no completada", err_msg)

    @staticmethod
    def _empty_metrics(corridos: int, huecos: int) -> dict:
        d = {k: None for k in _MEASURE_KEYS}
        d["Conteo puntos corridos"] = corridos
        d["Conteo huecos"] = huecos
        return d

    def closeEvent(self, event):
        self._stop_plc_monitor()
        if self._inspection_worker is not None and self._inspection_worker.isRunning():
            self._inspection_worker.wait(2500)
        if self._plc_worker is not None and self._plc_worker.isRunning():
            self._plc_worker.wait(1500)
        if self.camera_hik and self.camera_hik.is_connected:
            self.camera_hik.close()
        if self.camera_mock and self.camera_mock.is_connected:
            self.camera_mock.close()
        if self.plc_real:
            self.plc_real.disconnect()
        if self.plc_mock:
            self.plc_mock.disconnect()
        if hasattr(self, "qr_server") and self.qr_server:
            self.qr_server.stop()
        if hasattr(self, "db_conn") and self.db_conn:
            self.db_conn.close()
        event.accept()


def df_corridos_ok(df) -> bool:
    return df is not None
