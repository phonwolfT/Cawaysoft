import os
import cv2
import numpy as np
import torch
from typing import Optional, Tuple


class PoseDetector:
    """Detector de puntos anatómicos (Keypoints) usando YOLO Pose optimizado para GPU (FP16) y CPU."""

    def __init__(self, model_path: str = "best.pt", device: Optional[str] = None):
        self.model_path = model_path
        self.model = None
        self.use_cuda = torch.cuda.is_available()
        self.device = device or ("cuda:0" if self.use_cuda else "cpu")
        self.use_half = self.device.startswith("cuda")
        self._last_roi: Optional[Tuple[int, int, int, int]] = None
        self._load()

    def _load(self):
        if not os.path.exists(self.model_path):
            print(f"⚠️ [PoseDetector] Modelo no encontrado en {self.model_path}")
            return
        try:
            if self.use_cuda:
                # Evitar autotune lento de cuDNN ante tamaños dinámicos de ROI en RTX 50-series
                torch.backends.cudnn.benchmark = False
                torch.set_float32_matmul_precision("high")
            else:
                # Aprovechar núcleos de rendimiento en CPU (ej. i7-12700KF) si no hay CUDA
                cores = os.cpu_count() or 4
                torch.set_num_threads(max(1, min(cores, 12)))
            from ultralytics import YOLO
            self.model = YOLO(self.model_path)
            if self.use_cuda:
                gpu_name = torch.cuda.get_device_name(0)
                # Warm-up con los mismos tamaños de Etapa A (640) y Etapa C (1024)
                dummy = np.zeros((640, 640, 3), dtype=np.uint8)
                for sz in (640, 1024):
                    self.model.predict(
                        dummy, imgsz=sz, device=self.device, half=self.use_half, verbose=False
                    )
                torch.cuda.synchronize()
                print(f"✅ [PoseDetector] Modelo cargado en GPU: {gpu_name} ({self.device}, FP16={self.use_half})")
            else:
                print(f"✅ [PoseDetector] Modelo cargado en dispositivo: {self.device} (FP16={self.use_half})")
        except Exception as e:
            print(f"❌ [PoseDetector] Error al cargar modelo: {e}")
            self.model = None

    def is_loaded(self) -> bool:
        return self.model is not None

    def last_roi(self) -> Optional[Tuple[int, int, int, int]]:
        """Devuelve el último recorte (x_min, y_min, x_max, y_max) de la prenda detectada."""
        return self._last_roi

    @torch.inference_mode()
    def predict(self, image_input: np.ndarray | str) -> Optional[np.ndarray]:
        """Ejecuta inferencia en 2 etapas (localización de prenda + canvas de alta resolución)."""
        self._last_roi = None
        if self.model is None or image_input is None:
            return None

        img_orig = image_input if not isinstance(image_input, str) else cv2.imread(image_input)
        if img_orig is None:
            return None

        h_orig, w_orig = img_orig.shape[:2]

        # ETAPA A: Detección rápida del área de la prenda
        raw = self.model.predict(
            img_orig,
            imgsz=640,
            conf=0.4,
            device=self.device,
            half=self.use_half,
            verbose=False,
        )[0]
        if raw.boxes is None or len(raw.boxes) == 0:
            return None

        bx1, by1, bx2, by2 = raw.boxes.xyxy[0].cpu().numpy()
        bw, bh = bx2 - bx1, by2 - by1

        x_min = max(0, int(bx1 - bw * 0.15))
        y_min = max(0, int(by1 - bh * 0.15))
        x_max = min(w_orig, int(bx2 + bw * 0.15))
        y_max = min(h_orig, int(by2 + bh * 0.15))
        self._last_roi = (x_min, y_min, x_max, y_max)

        crop = img_orig[y_min:y_max, x_min:x_max]
        if crop.size == 0:
            return None

        # ETAPA B: Canvas cuadrado de 2048 con interpolación lineal rápida
        size_super = 2048
        scale = size_super / max(crop.shape[:2])
        crop_res = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)

        canvas = np.zeros((size_super, size_super, 3), dtype=np.uint8)
        off_x = (size_super - crop_res.shape[1]) // 2
        off_y = (size_super - crop_res.shape[0]) // 2
        canvas[off_y:off_y + crop_res.shape[0], off_x:off_x + crop_res.shape[1]] = crop_res

        # ETAPA C: Inferencia de Keypoints
        results = self.model.predict(
            canvas,
            imgsz=1024,
            conf=0.6,
            device=self.device,
            half=self.use_half,
            verbose=False,
        )[0]
        if results.keypoints is None or len(results.keypoints.xyn) == 0:
            return None

        # ETAPA D: Reconstrucción a coordenadas de la imagen 4K original
        kpts_norm = results.keypoints.xyn[0].cpu().numpy()
        real_kpts = np.zeros((len(kpts_norm), 2), dtype="float32")
        valid_pts = []

        for i, kp in enumerate(kpts_norm):
            if kp[0] == 0 and kp[1] == 0:
                continue
            kx_canvas, ky_canvas = kp[0] * size_super, kp[1] * size_super
            kx_res, ky_res = kx_canvas - off_x, ky_canvas - off_y
            rx = (kx_res / scale) + x_min
            ry = (ky_res / scale) + y_min
            real_kpts[i] = [rx, ry]
            valid_pts.append((rx, ry))

        # Ajustar el ROI estrechamente alrededor de los keypoints reales de la prenda (+8% margen)
        if len(valid_pts) >= 4:
            pts_arr = np.array(valid_pts)
            kx1, ky1 = pts_arr.min(axis=0)
            kx2, ky2 = pts_arr.max(axis=0)
            pad_x = max(80, int((kx2 - kx1) * 0.08))
            pad_y = max(80, int((ky2 - ky1) * 0.08))
            self._last_roi = (
                max(0, int(kx1 - pad_x)),
                max(0, int(ky1 - pad_y)),
                min(w_orig, int(kx2 + pad_x)),
                min(h_orig, int(ky2 + pad_y)),
            )

        return real_kpts
