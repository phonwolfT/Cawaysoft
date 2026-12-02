import time
import os
import glob
from typing import Dict, List, Optional, Tuple
import cv2
import numpy as np
from .base_camera import BaseCamera


class MockCamera(BaseCamera):
    """Cámara simulada para desarrollo y pruebas en laptop sin hardware conectado."""

    def __init__(self, sample_dir: str = "output/dataset"):
        super().__init__()
        self.sample_dir = sample_dir
        self.sample_images: List[str] = []
        self._load_samples()
        self.current_idx = 0
        self.interval = 1.0 / 25.0  # ~25 FPS
        self._params: Dict[str, float] = {
            "exposicion": 16667.0,
            "ganancia": 3.0,
            "gamma": 0.45,
        }

    def _load_samples(self):
        if os.path.exists(self.sample_dir):
            patterns = [os.path.join(self.sample_dir, "*.jpg"), os.path.join(self.sample_dir, "*.png")]
            for p in patterns:
                self.sample_images.extend(glob.glob(p))
        if self.sample_images:
            print(f"📷 [MockCamera] {len(self.sample_images)} imágenes de muestra encontradas en {self.sample_dir}")

    def list_devices(self) -> List[str]:
        self.last_error = ""
        return ["Cámara Simulada (Dev)"]

    def _generate_synthetic_frame(self) -> np.ndarray:
        """Crea un fotograma sintético con un fondo de mesa de inspección."""
        w, h = 1920, 1080
        img = np.full((h, w, 3), 45, dtype=np.uint8)

        # Líneas guía de mesa de corte / inspección
        cv2.rectangle(img, (200, 150), (w - 200, h - 150), (70, 70, 70), 2)
        cv2.line(img, (w // 2, 0), (w // 2, h), (55, 55, 55), 1)
        cv2.line(img, (0, h // 2), (w, h // 2), (55, 55, 55), 1)

        # Dibujar una silueta de chompa esquemática
        pts_chompa = np.array([
            [w // 2 - 120, 220], [w // 2 + 120, 220],  # Cuello
            [w // 2 + 280, 290], [w - 380, 520], [w - 440, 580], [w // 2 + 250, 420],  # Manga der
            [w // 2 + 220, 840], [w // 2 - 220, 840],  # Cintura
            [w // 2 - 250, 420], [440, 580], [380, 520], [w // 2 - 280, 290],  # Manga izq
        ], np.int32)
        cv2.fillPoly(img, [pts_chompa], (110, 80, 60))
        cv2.polylines(img, [pts_chompa], True, (150, 110, 90), 3)

        # Marca de agua y timestamp
        cv2.putText(img, "CAWAYSOFT - MODO SIMULACION CAMARA", (40, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 220, 255), 2, cv2.LINE_AA)
        cv2.putText(img, time.strftime("%Y-%m-%d %H:%M:%S"), (40, 100),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (180, 180, 180), 1, cv2.LINE_AA)
        return img

    def open(self, device_index: int = 0) -> bool:
        self.is_connected = True
        self.last_error = ""
        self.status_changed.emit("Cámara Simulada Conectada", True)
        return True

    def close(self) -> None:
        self.stop_stream()
        self.is_connected = False
        self.status_changed.emit("Cámara Simulada Desconectada", False)

    def start_stream(self) -> None:
        if not self.is_streaming:
            self.is_streaming = True
            self.is_running = True
            self.start()

    def stop_stream(self) -> None:
        self.is_streaming = False
        self.is_running = False
        self.wait(500)

    def set_capture_mode(self, mode: str) -> Tuple[bool, str]:
        self.capture_mode = mode
        return True, f"Modo simulación: {mode}"

    def get_parameters(self) -> Tuple[bool, Dict[str, float], str]:
        return True, dict(self._params), "Parámetros simulados obtenidos"

    def set_parameters(
        self,
        exposicion: float,
        ganancia: float,
        gamma: float,
        frame_rate: Optional[float] = None,
    ) -> Tuple[bool, str]:
        self._params = {
            "exposicion": float(exposicion),
            "ganancia": float(ganancia),
            "gamma": float(gamma),
        }
        return True, "Parámetros simulados actualizados"

    def grab_frame(self, timeout_ms: int = 3000) -> Optional[np.ndarray]:
        return self._get_next_frame()

    def _get_next_frame(self) -> np.ndarray:
        if self.sample_images:
            path = self.sample_images[self.current_idx % len(self.sample_images)]
            self.current_idx += 1
            img = cv2.imread(path)
            if img is not None:
                return img
        return self._generate_synthetic_frame()

    def run(self):
        while self.is_running:
            frame = self._get_next_frame()
            self.frame_received.emit(frame)
            time.sleep(self.interval)
