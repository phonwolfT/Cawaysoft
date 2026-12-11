import re
import shutil
from pathlib import Path
from typing import Dict, Optional, Union

import cv2
import numpy as np

DEFAULT_MEDIA_ROOT = Path(__file__).resolve().parent / "media"


def to_relative_media_path(path: Optional[Union[str, Path]], root_dir: Optional[Union[str, Path]] = None) -> str:
    """Convierte una ruta dentro de back/db/media/ a ruta relativa portable con '/'.
    Si la ruta está fuera de media (p. ej. carpeta externa o temporal), se conserva tal cual.
    """
    if not path:
        return ""
    raw = str(path).strip()
    if not raw:
        return ""
    p = Path(raw)
    if not p.is_absolute():
        return raw.replace("\\", "/")
    base = Path(root_dir).resolve() if root_dir else DEFAULT_MEDIA_ROOT.resolve()
    try:
        return p.resolve().relative_to(base).as_posix()
    except ValueError:
        return raw


def resolve_media_path(path: Optional[Union[str, Path]], root_dir: Optional[Union[str, Path]] = None) -> str:
    """Resuelve una ruta relativa a back/db/media/ hacia su ruta absoluta actual.
    Mantiene compatibilidad total con rutas absolutas guardadas previamente.
    """
    if not path:
        return ""
    raw = str(path).strip()
    if not raw:
        return ""
    p = Path(raw)
    if p.is_absolute():
        return raw
    base = Path(root_dir).resolve() if root_dir else DEFAULT_MEDIA_ROOT.resolve()
    return str((base / p).resolve())


def _slugify(value: str) -> str:
    """Convierte un nombre de empresa/lote/prenda en nombre de carpeta seguro."""
    cleaned = re.sub(r"[^\w\s-]", "", value.strip(), flags=re.UNICODE)
    cleaned = re.sub(r"[-\s]+", "_", cleaned)
    return cleaned or "item"


class MediaStorage:
    """Almacena en disco las imágenes analizadas (defectos, medidas, original) y los reportes PDF
    organizados jerárquicamente por empresa / lote / prenda, devolviendo rutas absolutas para SQLite.
    """

    def __init__(self, root_dir: Optional[Union[str, Path]] = None, jpg_quality: int = 92):
        self.root_dir = Path(root_dir).resolve() if root_dir else DEFAULT_MEDIA_ROOT
        self.jpg_quality = max(50, min(100, int(jpg_quality)))
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def garment_dir(self, empresa: str, lote: str, codigo_prenda: str) -> Path:
        folder = self.root_dir / _slugify(empresa) / _slugify(lote) / _slugify(codigo_prenda)
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def save_image(self, img_bgr: Optional[np.ndarray], target_path: Path) -> str:
        if img_bgr is None:
            return ""
        target_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            ok, buf = cv2.imencode(".jpg", img_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), self.jpg_quality])
            if ok:
                target_path.write_bytes(buf.tobytes())
                return str(target_path.resolve())
        except Exception:
            pass
        # Fallback con PIL si OpenCV tiene incompatibilidad de ABI con NumPy
        from PIL import Image

        arr = np.asarray(img_bgr, dtype=np.uint8)
        if arr.ndim == 3 and arr.shape[2] == 3:
            arr = arr[:, :, ::-1]  # BGR -> RGB
        Image.fromarray(arr).save(str(target_path), format="JPEG", quality=self.jpg_quality)
        return str(target_path.resolve())

    def save_garment_bundle(
        self,
        empresa: str,
        lote: str,
        codigo_prenda: str,
        frontal_orig: Optional[np.ndarray] = None,
        posterior_orig: Optional[np.ndarray] = None,
        frontal_defects: Optional[np.ndarray] = None,
        posterior_defects: Optional[np.ndarray] = None,
        frontal_measures: Optional[np.ndarray] = None,
        posterior_measures: Optional[np.ndarray] = None,
    ) -> Dict[str, str]:
        """Guarda las 6 imágenes de la inspección de una prenda y retorna sus rutas."""
        gdir = self.garment_dir(empresa, lote, codigo_prenda)
        return {
            "img_frontal_orig": self.save_image(frontal_orig, gdir / "frontal_original.jpg"),
            "img_posterior_orig": self.save_image(posterior_orig, gdir / "posterior_original.jpg"),
            "img_frontal_defects": self.save_image(frontal_defects, gdir / "frontal_defectos.jpg"),
            "img_posterior_defects": self.save_image(posterior_defects, gdir / "posterior_defectos.jpg"),
            "img_frontal_measures": self.save_image(frontal_measures, gdir / "frontal_medidas.jpg"),
            "img_posterior_measures": self.save_image(posterior_measures, gdir / "posterior_medidas.jpg"),
            "pdf_target": str((gdir / f"Reporte_{_slugify(codigo_prenda)}.pdf").resolve()),
        }

    def delete_company_media(self, empresa: str) -> None:
        target = self.root_dir / _slugify(empresa)
        if target.exists() and target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
