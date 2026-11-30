import os
import cv2
import numpy as np
import pandas as pd
import torch
from typing import Tuple, Optional

class DefectDetector:
    """Detector de defectos por parches en imágenes de alta resolución usando SAHI y YOLO."""

    COLUMNS = ['clase', 'confianza', 'xmin', 'ymin', 'xmax', 'ymax']

    def __init__(self, model_path: str = "bestdefect.pt", device: Optional[str] = None):
        self.model_path = model_path
        self.model = None
        self.device = device or ("cuda:0" if torch.cuda.is_available() else "cpu")
        self._load()

    def _load(self):
        if not os.path.exists(self.model_path):
            print(f"⚠️ [DefectDetector] Modelo no encontrado en {self.model_path}")
            return
        try:
            from ultralytics import YOLO
            self.model = YOLO(self.model_path)
            print(f"✅ [DefectDetector] Modelo cargado en dispositivo: {self.device}")
        except Exception as e:
            print(f"❌ [DefectDetector] Error al cargar modelo de defectos: {e}")
            self.model = None

    def is_loaded(self) -> bool:
        return self.model is not None

    def predict_sahi(self, image_input: np.ndarray | str,
                     conf_threshold: float = 0.25,
                     slice_size: int = 1280,
                     overlap: float = 0.2) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Detecta huecos y puntos corridos mediante inferencia por mosaicos (tiling)."""
        if self.model is None or image_input is None:
            return pd.DataFrame(columns=self.COLUMNS), pd.DataFrame(columns=self.COLUMNS)

        img = image_input.copy() if not isinstance(image_input, str) else cv2.imread(image_input)
        if img is None:
            return pd.DataFrame(columns=self.COLUMNS), pd.DataFrame(columns=self.COLUMNS)

        try:
            from sahi import AutoDetectionModel
            from sahi.predict import get_sliced_prediction

            sahi_device = "cuda:0" if torch.cuda.is_available() else "cpu"
            detection_model = AutoDetectionModel.from_pretrained(
                model_type='yolov8',
                model=self.model,
                confidence_threshold=conf_threshold,
                device=sahi_device
            )

            result = get_sliced_prediction(
                img,
                detection_model,
                slice_height=slice_size,
                slice_width=slice_size,
                overlap_height_ratio=overlap,
                overlap_width_ratio=overlap,
                verbose=0
            )

            detections = []
            for obj in result.object_prediction_list:
                cat = obj.category.name.lower()
                bbox = obj.bbox.to_voc_bbox()
                detections.append({
                    'clase': cat,
                    'confianza': float(obj.score.value),
                    'xmin': int(bbox[0]),
                    'ymin': int(bbox[1]),
                    'xmax': int(bbox[2]),
                    'ymax': int(bbox[3])
                })

            if detections:
                df_all = pd.DataFrame(detections)
                df_huecos = df_all[df_all['clase'] == 'hueco'].reset_index(drop=True)
                df_corridos = df_all[df_all['clase'] == 'corrido'].reset_index(drop=True)
            else:
                df_huecos = pd.DataFrame(columns=self.COLUMNS)
                df_corridos = pd.DataFrame(columns=self.COLUMNS)

            return df_huecos, df_corridos

        except Exception as e:
            print(f"❌ [DefectDetector] Error durante predicción SAHI: {e}")
            return pd.DataFrame(columns=self.COLUMNS), pd.DataFrame(columns=self.COLUMNS)
