import cv2
import numpy as np
from typing import Tuple, Optional, List

class HomographyManager:
    """Manejo de calibración geométrica, detección de ArUcos y transformación a cm reales."""
    
    DEFAULT_ANCHO_CM = 168.4
    DEFAULT_ALTO_CM = 59.0
    DEFAULT_PTS_FOTO = np.array([
        [405.0, 451.5],     # TL
        [3962.0, 438.75],   # TR
        [3957.75, 1675.25], # BR
        [411.0, 1684.75]    # BL
    ], dtype="float32")

    def __init__(self, ancho_cm: float = DEFAULT_ANCHO_CM, alto_cm: float = DEFAULT_ALTO_CM, pts_foto: Optional[np.ndarray] = None):
        self.ancho_cm = ancho_cm
        self.alto_cm = alto_cm
        self.pts_foto = pts_foto if pts_foto is not None else self.DEFAULT_PTS_FOTO.copy()
        self.pts_reales = np.array([
            [0, 0],
            [self.ancho_cm, 0],
            [self.ancho_cm, self.alto_cm],
            [0, self.alto_cm]
        ], dtype="float32")
        self.M = cv2.getPerspectiveTransform(self.pts_foto, self.pts_reales)

    def update_calibration(self, pts_foto: np.ndarray, ancho_cm: Optional[float] = None, alto_cm: Optional[float] = None):
        """Actualiza la matriz de homografía M con nuevos puntos o dimensiones."""
        if ancho_cm is not None:
            self.ancho_cm = ancho_cm
        if alto_cm is not None:
            self.alto_cm = alto_cm
        self.pts_foto = pts_foto.astype("float32")
        self.pts_reales = np.array([
            [0, 0],
            [self.ancho_cm, 0],
            [self.ancho_cm, self.alto_cm],
            [0, self.alto_cm]
        ], dtype="float32")
        self.M = cv2.getPerspectiveTransform(self.pts_foto, self.pts_reales)

    def points_to_cm(self, points: np.ndarray) -> np.ndarray:
        """Transforma puntos (N, 2) de coordenadas de píxeles a centímetros reales.
        Los keypoints ausentes (0, 0) o no finitos se marcan como NaN para evitar medidas falsas.
        """
        if points is None or len(points) == 0:
            return np.zeros((0, 2), dtype="float32")
        pts = np.asarray(points, dtype="float32")
        if pts.ndim == 1:
            pts = pts.reshape(1, 2)
        invalid_mask = ((pts[:, 0] == 0.0) & (pts[:, 1] == 0.0)) | (~np.isfinite(pts).all(axis=1))
        safe_pts = np.where(invalid_mask[:, None], 0.0, pts).astype("float32")
        reshaped = safe_pts.reshape(-1, 1, 2)
        transformed = cv2.perspectiveTransform(reshaped, self.M).reshape(-1, 2)
        if np.any(invalid_mask):
            transformed = transformed.astype("float32", copy=True)
            transformed[invalid_mask] = np.nan
        return transformed

    def verify_arucos(self, image: np.ndarray, max_error_px: float = 15.0) -> Tuple[bool, Optional[float]]:
        """Verifica si los 4 ArUco detectados coinciden con la calibración actual.
        Retorna (ok, max_desviacion_px). Si no se ven los 4 marcadores, retorna (False, None).
        """
        corners, _ = self.detect_arucos(image)
        ordered = self.order_aruco_corners(corners)
        if ordered is None:
            return False, None
        diffs = np.linalg.norm(ordered - self.pts_foto, axis=1)
        max_err = float(np.max(diffs))
        return max_err <= max_error_px, round(max_err, 2)

    @staticmethod
    def detect_arucos(image: np.ndarray) -> Tuple[Optional[np.ndarray], Optional[np.ndarray]]:
        """Detecta marcadores ArUco usando DICT_4X4_1000 con refinamiento sub-píxel."""
        if image is None:
            return None, None
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_1000)
        params = cv2.aruco.DetectorParameters()
        params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        detector = cv2.aruco.ArucoDetector(aruco_dict, params)
        corners, ids, _ = detector.detectMarkers(gray)
        return corners, ids

    @staticmethod
    def order_aruco_corners(corners_list: List) -> Optional[np.ndarray]:
        """Extrae y ordena los 4 centros de ArUcos en [TL, TR, BR, BL]."""
        if corners_list is None or len(corners_list) != 4:
            return None
        centros = [np.mean(c[0], axis=0) for c in corners_list]
        pts = np.array(centros, dtype="float32")
        
        # Ordenamiento por Y (los dos superiores vs los dos inferiores)
        pts_y = pts[np.argsort(pts[:, 1])]
        top = pts_y[:2]
        tl = top[np.argmin(top[:, 0])]
        tr = top[np.argmax(top[:, 0])]
        
        bottom = pts_y[2:]
        bl = bottom[np.argmin(bottom[:, 0])]
        br = bottom[np.argmax(bottom[:, 0])]
        return np.array([tl, tr, br, bl], dtype="float32")
