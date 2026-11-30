import os
import cv2
import numpy as np
import torch
from typing import Optional

class PoseDetector:
    """Detector de puntos anatómicos (Keypoints) usando YOLO Pose."""

    def __init__(self, model_path: str = "best.pt", device: Optional[str] = None):
        self.model_path = model_path
        self.model = None
        self.device = device or ("cuda:0" if torch.cuda.is_available() else "cpu")
        self._load()

    def _load(self):
        if not os.path.exists(self.model_path):
            print(f"⚠️ [PoseDetector] Modelo no encontrado en {self.model_path}")
            return
        try:
            from ultralytics import YOLO
            self.model = YOLO(self.model_path)
            print(f"✅ [PoseDetector] Modelo cargado en dispositivo: {self.device}")
        except Exception as e:
            print(f"❌ [PoseDetector] Error al cargar modelo: {e}")
            self.model = None

    def is_loaded(self) -> bool:
        return self.model is not None

    def predict(self, image_input: np.ndarray | str) -> Optional[np.ndarray]:
        """Ejecuta inferencia en 2 etapas (localización de prenda + canvas de alta resolución)."""
        if self.model is None or image_input is None:
            return None

        img_orig = image_input.copy() if not isinstance(image_input, str) else cv2.imread(image_input)
        if img_orig is None:
            return None

        h_orig, w_orig = img_orig.shape[:2]

        # ETAPA A: Detección del área de la prenda
        raw = self.model.predict(img_orig, imgsz=640, conf=0.4, device=self.device, verbose=False)[0]
        if raw.boxes is None or len(raw.boxes) == 0:
            return None

        bx1, by1, bx2, by2 = raw.boxes.xyxy[0].cpu().numpy()
        bw, bh = bx2 - bx1, by2 - by1

        x_min = max(0, int(bx1 - bw * 0.2))
        y_min = max(0, int(by1 - bh * 0.2))
        x_max = min(w_orig, int(bx2 + bw * 0.2))
        y_max = min(h_orig, int(by2 + bh * 0.2))

        crop = img_orig[y_min:y_max, x_min:x_max]
        if crop.size == 0:
            return None

        # ETAPA B: Canvas cuadrado de 2048 para máxima resolución de mangas y puños
        size_super = 2048
        scale = size_super / max(crop.shape[:2])
        crop_res = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_LANCZOS4)

        canvas = np.zeros((size_super, size_super, 3), dtype=np.uint8)
        off_x = (size_super - crop_res.shape[1]) // 2
        off_y = (size_super - crop_res.shape[0]) // 2
        canvas[off_y:off_y + crop_res.shape[0], off_x:off_x + crop_res.shape[1]] = crop_res

        # ETAPA C: Inferencia de Keypoints
        results = self.model.predict(canvas, imgsz=1024, conf=0.6, device=self.device, verbose=False)[0]
        if results.keypoints is None or len(results.keypoints.xyn) == 0:
            return None

        # ETAPA D: Reconstrucción a coordenadas de la imagen 4K original
        kpts_norm = results.keypoints.xyn[0].cpu().numpy()
        real_kpts = np.zeros((len(kpts_norm), 2), dtype="float32")

        for i, kp in enumerate(kpts_norm):
            if kp[0] == 0 and kp[1] == 0:
                continue
            kx_canvas, ky_canvas = kp[0] * size_super, kp[1] * size_super
            kx_res, ky_res = kx_canvas - off_x, ky_canvas - off_y
            real_kpts[i] = [
                (kx_res / scale) + x_min,
                (ky_res / scale) + y_min
            ]

        return real_kpts
