"""
=====================================================================================
 SIMULACIÓN  (TEMPORAL)  -  BORRAR ESTE ARCHIVO CUANDO HAYA CÁMARA REAL
=====================================================================================
Reemplaza a la cámara mientras se desarrolla la interfaz:

  * "Tomar foto frontal / posterior"  ->  carga  imagenes-prueva/frontal.jpg  y  posterior.jpg
  * "Disparar inspección"             ->  corre el MISMO pipeline real de main_window.run_inspection
                                          (pose + defectos + homografía + tolerancias) sobre esas fotos

Para quitar la simulación:
  1. Borrar este archivo (ui/simulation.py).
  2. En ui/preview_components.py (o en main_window cuando se conecte), reemplazar
     `SimulationEngine.load_image(...)` por la foto real de la cámara y
     `SimulationEngine.analyze(...)` por la llamada al pipeline con esos frames.
  3. Opcional: borrar la carpeta imagenes-prueva.
=====================================================================================
"""
import os
import time
from typing import Dict, Optional

import cv2
import numpy as np

from ..core.vision.homography import HomographyManager
from ..core.vision.measurements import MeasurementEngine
from ..core.data_manager import DataManager

# Carpeta con las fotos de prueba (ruta base = carpeta cawaysoft)
BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TEST_DIR = os.path.join(BASE_DIR, "imagenes-prueva")
TEST_IMAGES = {"front": "frontal.jpg", "back": "posterior.jpg"}

_MEASURE_KEYS = ["Contorno de Pecho", "Ancho de Cuello", "Largo manga izquierda", "Largo manga derecha",
                 "Ancho manga izquierda", "Ancho manga derecha", "Ancho puño izquierdo", "Ancho puño derecho",
                 "Ancho de Cintura", "Ancho de Pretina", "Largo de Cuerpo"]


def _empty_metrics(corridos: int, huecos: int) -> dict:
    d = {k: 0.0 for k in _MEASURE_KEYS}
    d.update({"Conteo puntos corridos": corridos, "Conteo huecos": huecos})
    return d


class SimulationEngine:
    """Cámara + pipeline de inspección simulados con las fotos de imagenes-prueva."""

    def __init__(self):
        self._pose = None
        self._defects = None
        self._homography = HomographyManager()
        self._data = DataManager(dimensions_csv=os.path.join(BASE_DIR, "assets", "dimensions.csv"),
                                 output_csv="output/medidas_chompa.csv")
        self.frames: Dict[str, Optional[np.ndarray]] = {"front": None, "back": None}

    # ---- "cámara" ----------------------------------------------------
    def load_image(self, which: str) -> Optional[np.ndarray]:
        """which = "front" | "back". Devuelve la foto de prueba (BGR) o None si no existe."""
        path = os.path.join(TEST_DIR, TEST_IMAGES[which])
        img = cv2.imread(path) if os.path.exists(path) else None
        if img is None:
            print(f"❌ [Simulación] No se pudo leer {path}")
        self.frames[which] = img
        return img

    # ---- modelos (se cargan la primera vez que se dispara) -----------
    def _ensure_models(self) -> None:
        if self._pose is not None:
            return
        from ..core.ai.pose_detector import PoseDetector
        from ..core.ai.defect_detector import DefectDetector

        def find(name):
            p = os.path.join(BASE_DIR, "models", name)
            return p if os.path.exists(p) else os.path.join(BASE_DIR, "..", name)

        self._pose = PoseDetector(find("best.pt"))
        self._defects = DefectDetector(find("bestdefect.pt"))

    # ---- pipeline (igual que main_window.run_inspection) -------------
    def _analyze_face(self, frame: np.ndarray, flipped: bool):
        kpts = self._pose.predict(frame)
        df_h, df_c = self._defects.predict_sahi(frame)
        n_h = len(df_h) if df_h is not None else 0
        n_c = len(df_c) if df_c is not None else 0
        if kpts is not None and len(kpts) > 0:
            metrics = MeasurementEngine.calculate_metrics(
                self._homography.points_to_cm(kpts), is_flipped=flipped,
                conteo_corridos=n_c, conteo_huecos=n_h)
        else:
            metrics = _empty_metrics(n_c, n_h)
        return kpts, df_h, df_c, metrics, n_h, n_c

    def analyze(self, gender: str, size: str) -> Optional[dict]:
        """Analiza las 2 fotos cargadas. Devuelve todo lo que necesitan las pantallas."""
        front, back = self.frames["front"], self.frames["back"]
        if front is None or back is None:
            return None
        self._ensure_models()

        kf, hf, cf, mf, nhf, ncf = self._analyze_face(front, flipped=False)
        kp, hp, cp, mp, nhp, ncp = self._analyze_face(back, flipped=True)

        combined = {"img_dir1": TEST_IMAGES["front"], "img_dir2": TEST_IMAGES["back"],
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "Conteo puntos corridos": ncf + ncp, "Conteo huecos": nhf + nhp}
        for k in _MEASURE_KEYS:
            combined[k] = round((mf[k] + mp[k]) / 2, 2)

        result = self._data.evaluate_inspection(combined, gender, size)
        eval_f = self._data.evaluate_inspection(mf, gender, size)
        eval_p = self._data.evaluate_inspection(mp, gender, size)

        # Incluir las cotas adicionales (puntos 10-11, 12-13, 14-15) en eval_f/eval_p/result para que muestren su medida en cm
        for extra_k in ("Ancho de Cintura", "Ancho de Pretina", "Largo de Cuerpo"):
            if extra_k not in eval_f["detalles"] and extra_k in mf:
                eval_f["detalles"][extra_k] = {"valor": mf[extra_k], "aprobado": True}
            if extra_k not in eval_p["detalles"] and extra_k in mp:
                eval_p["detalles"][extra_k] = {"valor": mp[extra_k], "aprobado": True}
            if extra_k not in result["detalles"] and extra_k in combined:
                result["detalles"][extra_k] = {"valor": combined[extra_k], "aprobado": True}

        return {
            # imágenes procesadas, separadas: defectos por un lado, medidas por otro
            "defects_front": MeasurementEngine.draw_defects(front, hf, cf),
            "defects_back": MeasurementEngine.draw_defects(back, hp, cp),
            "measures_front": MeasurementEngine.draw_measurements(front, kf, eval_f["detalles"], False),
            "measures_back": MeasurementEngine.draw_measurements(back, kp, eval_p["detalles"], True),
            # números
            "result": result,                 # estado, color, detalles
            "metrics_front": mf, "metrics_back": mp,
            "huecos": nhf + nhp, "corridos": ncf + ncp,
        }
