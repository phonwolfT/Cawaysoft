import os
import re
import socket
from pathlib import Path
from typing import Optional, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw
from reportlab.graphics.barcode import qrencoder

from ..db.storage import DEFAULT_MEDIA_ROOT, _slugify

# =============================================================================
# CONFIGURACIÓN DEL DOMINIO / URL BASE DE LOS CÓDIGOS QR
# =============================================================================
# 1. Mientras estés en pruebas locales, si PUBLIC_REPORT_BASE_URL está vacío o en "AUTO_LOCAL",
#    se usa automáticamente la IP local de tu PC en el puerto 8765 (ej. http://192.168.1.35:8765/reporte)
#    para que puedas abrir el PDF en tu navegador o escaneando el QR en la misma red Wi-Fi.
# 2. Cuando tengas tu propio dominio, solo cambia PUBLIC_REPORT_BASE_URL en front/.env o aquí abajo:
#    Ejemplo: PUBLIC_REPORT_BASE_URL = "https://midominio.com/reporte"
# =============================================================================
LOCAL_QR_PORT = int(os.environ.get("LOCAL_QR_PORT", "8765"))


def detect_local_ip() -> str:
    """Detecta la IP de red local (LAN/Wi-Fi) de la PC, o '127.0.0.1' si está desconectada."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def get_report_base_url() -> str:
    """Devuelve la URL base configurada (dominio propio si existe, o servidor local automático)."""
    env_url = os.environ.get("PUBLIC_REPORT_BASE_URL", "").strip()
    if env_url and env_url.upper() != "AUTO_LOCAL":
        return env_url.rstrip("/")
    ip = detect_local_ip()
    return f"http://{ip}:{LOCAL_QR_PORT}/reporte"


def _company_prefix(empresa: str) -> str:
    words = [w for w in re.split(r"[\W_]+", empresa or "") if w]
    if not words:
        return "EMP"
    if len(words) == 1:
        return words[0][:3].upper()
    return "".join(w[0] for w in words[:3]).upper()


def build_garment_serial(empresa: str, lote: str, codigo_prenda: str) -> str:
    """Genera un código único de estampado para la prenda, ej. 'IS-L01-P0001'."""
    pref = _company_prefix(empresa)
    nums = re.findall(r"\d+", lote or "")
    l_tag = f"L{int(nums[-1]):02d}" if nums else "L01"
    p_tag = (codigo_prenda or "P0001").replace("-", "").upper()
    return f"{pref}-{l_tag}-{p_tag}"


def build_garment_qr_url(empresa: str, lote: str, codigo_prenda: str, pdf_path: str = "") -> str:
    """Construye el link de validación del reporte PDF de la prenda para el QR."""
    serial = build_garment_serial(empresa, lote, codigo_prenda)
    base = get_report_base_url()
    return f"{base}/prenda/{serial}"


def build_lot_qr_url(empresa: str, lote: str) -> str:
    """Construye el link de validación del reporte general del lote para el QR."""
    pref = _company_prefix(empresa)
    nums = re.findall(r"\d+", lote or "")
    l_tag = f"L{int(nums[-1]):02d}" if nums else _slugify(lote).upper()
    base = get_report_base_url()
    return f"{base}/lote/{pref}-{l_tag}"


class QRService:
    """Generador ligero de códigos QR en PNG (alta resolución)."""

    def __init__(self, media_root: Optional[Union[str, Path]] = None):
        self.media_root = Path(media_root).resolve() if media_root else DEFAULT_MEDIA_ROOT
        self.media_root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def render_qr_pil(payload: str, box_size: int = 10, border: int = 3) -> Image.Image:
        """Renderiza una matriz QR limpia usando ReportLab qrencoder + Pillow."""
        qr = qrencoder.QRCode(None, qrencoder.QRErrorCorrectLevel.M)
        qr.addData(payload)
        qr.make()
        matrix = qr.modules
        n = len(matrix)
        total_modules = n + 2 * border
        img_px = total_modules * box_size

        img = Image.new("RGB", (img_px, img_px), (255, 255, 255))
        draw = ImageDraw.Draw(img)
        for r_idx, row in enumerate(matrix):
            for c_idx, val in enumerate(row):
                if val:
                    x0 = (c_idx + border) * box_size
                    y0 = (r_idx + border) * box_size
                    draw.rectangle([x0, y0, x0 + box_size - 1, y0 + box_size - 1], fill=(17, 24, 39))
        return img

    @classmethod
    def render_qr_bgr(cls, payload: str, box_size: int = 10, border: int = 3) -> np.ndarray:
        """Devuelve la imagen QR como arreglo NumPy BGR (compatible con OpenCV y PyQt)."""
        pil_img = cls.render_qr_pil(payload, box_size=box_size, border=border)
        arr = np.asarray(pil_img, dtype=np.uint8)
        return arr[:, :, ::-1].copy()

    def ensure_garment_qr(self, empresa: str, lote: str, codigo_prenda: str, pdf_path: str = "") -> Tuple[str, str, str]:
        """Genera el PNG del QR de la prenda con la URL actual (local o dominio) y retorna (qr_png_path, qr_url, serial)."""
        serial = build_garment_serial(empresa, lote, codigo_prenda)
        url = build_garment_qr_url(empresa, lote, codigo_prenda, pdf_path)
        folder = self.media_root / _slugify(empresa) / _slugify(lote) / _slugify(codigo_prenda)
        folder.mkdir(parents=True, exist_ok=True)
        qr_path = folder / f"QR_{serial}.png"
        img = self.render_qr_pil(url, box_size=12, border=3)
        img.save(str(qr_path), "PNG")
        return str(qr_path.resolve()), url, serial

    def ensure_lot_qr(self, empresa: str, lote: str) -> Tuple[str, str]:
        """Genera el PNG del QR general del lote y retorna (qr_png_path, qr_url)."""
        url = build_lot_qr_url(empresa, lote)
        folder = self.media_root / _slugify(empresa) / _slugify(lote)
        folder.mkdir(parents=True, exist_ok=True)
        qr_path = folder / f"QR_Lote_{_slugify(lote)}.png"
        img = self.render_qr_pil(url, box_size=12, border=3)
        img.save(str(qr_path), "PNG")
        return str(qr_path.resolve()), url
