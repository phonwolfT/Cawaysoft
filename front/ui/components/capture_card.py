import os
from typing import Callable, Optional, Union

from PyQt6.QtWidgets import (
    QFrame, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QStackedLayout, QSizePolicy
)
from PyQt6.QtGui import QPixmap, QImage, QIcon
from PyQt6.QtCore import Qt, pyqtSignal

from .action_button import ActionButton

_ICONS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "icons")


def _to_pixmap(img) -> QPixmap:
    """Acepta QPixmap, QImage o np.ndarray (BGR/gris)."""
    if isinstance(img, QPixmap):
        return img
    if isinstance(img, QImage):
        return QPixmap.fromImage(img)
    h, w = img.shape[:2]
    if img.ndim == 2:
        qimg = QImage(img.data, w, h, w, QImage.Format.Format_Grayscale8)
    else:
        qimg = QImage(img.data, w, h, 3 * w, QImage.Format.Format_BGR888)
    return QPixmap.fromImage(qimg.copy())


class _ScaledImageLabel(QLabel):
    """QLabel que reescala su imagen (manteniendo proporción) cada vez que cambia de tamaño."""

    def __init__(self):
        super().__init__()
        self._source: Optional[QPixmap] = None
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)

    def set_source(self, pixmap: Optional[QPixmap]) -> None:
        self._source = pixmap
        if pixmap is None:
            self.clear()
        else:
            self._rescale()

    def _rescale(self) -> None:
        if self._source is not None and self.width() > 1 and self.height() > 1:
            self.setPixmap(self._source.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rescale()


class CaptureCard(QFrame):
    """Tarjeta con título + resolución, área de imagen y (opcional) botón de acción.

        # Con botón (pantalla de Inspección)
        card = CaptureCard("Cara 1: vista frontal (delantera)", "4096 × 2160",
                           button_text="Tomar foto frontal", on_click=self.tomar_frontal)

        # Solo visor, sin botón (Defectos, Medidas, Patrones)
        card = CaptureCard("Vista frontal", button_text=None)

        card.set_image(frame)   # QImage / QPixmap / ndarray (actualiza la resolución)
        card.clear_image()      # vuelve a "Sin imagen"
    """

    capture_clicked = pyqtSignal()

    def __init__(
        self,
        title: str,
        resolution: str = "",
        button_text: Optional[str] = "Tomar foto",
        on_click: Optional[Callable[[], None]] = None,
        placeholder_text: str = "Sin imagen",
        placeholder_icon: Optional[Union[str, QIcon]] = None,
        min_height: int = 260,
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("CaptureCard")
        self.setStyleSheet("""
            QFrame#CaptureCard {
                background-color: #FFFFFF;
                border: 1px solid #E5E7EB;
                border-radius: 14px;
            }
            QFrame#CaptureCard QLabel { background: transparent; border: none; }
        """)
        self._pixmap: Optional[QPixmap] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 14)
        root.setSpacing(10)

        # Encabezado: título (izq) + texto a la derecha (resolución, talla, ...)
        header = QHBoxLayout()
        self._lbl_title = QLabel(title)
        self._lbl_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #111827;")
        self._lbl_res = QLabel(resolution)
        self._lbl_res.setStyleSheet("font-size: 10px; color: #6B7280;")
        header.addWidget(self._lbl_title)
        header.addStretch()
        header.addWidget(self._lbl_res)
        root.addLayout(header)

        # Área de imagen (placeholder punteado <-> imagen)
        self._area = QFrame()
        self._area.setObjectName("CaptureArea")
        self._area.setMinimumHeight(min_height)
        self._area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._area.setStyleSheet(self._PLACEHOLDER_CSS)
        stack = QStackedLayout(self._area)

        placeholder = QWidget()
        ph_layout = QVBoxLayout(placeholder)
        ph_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ph_layout.setSpacing(8)
        self._ph_icon = QLabel()
        self._ph_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._ph_text = QLabel(placeholder_text)
        self._ph_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._ph_text.setStyleSheet("font-size: 11px; color: #6B7280;")
        ph_layout.addWidget(self._ph_icon)
        ph_layout.addWidget(self._ph_text)
        self.set_placeholder_icon(placeholder_icon)

        self._img_label = _ScaledImageLabel()


        stack.addWidget(placeholder)
        stack.addWidget(self._img_label)
        self._stack = stack
        root.addWidget(self._area, 1)

        # Botón (opcional)
        self.button: Optional[ActionButton] = None
        if button_text is not None:
            btn_row = QHBoxLayout()
            self.button = ActionButton(button_text)
            self.button.clicked.connect(self.capture_clicked.emit)
            if on_click is not None:
                self.capture_clicked.connect(on_click)
            btn_row.addWidget(self.button)
            btn_row.addStretch()
            root.addLayout(btn_row)

    _PLACEHOLDER_CSS = """
        QFrame#CaptureArea {
            background-color: #EFEFEF;
            border: 2px dashed #D1D5DB;
            border-radius: 12px;
        }
    """
    _IMAGE_CSS = "QFrame#CaptureArea { background-color: #D9D9D9; border: none; border-radius: 12px; }"

    # ---- API pública -------------------------------------------------
    def set_title(self, title: str) -> None:
        self._lbl_title.setText(title)

    def set_resolution(self, text: str) -> None:
        """Texto de la esquina superior derecha (resolución, talla, etc.)."""
        self._lbl_res.setText(text)

    def set_button_text(self, text: str) -> None:
        if self.button is not None:
            self.button.setText(text)

    def set_placeholder_text(self, text: str) -> None:
        self._ph_text.setText(text)

    def set_placeholder_icon(self, icon: Optional[Union[str, QIcon]] = None) -> None:
        icon = icon or os.path.join(_ICONS_DIR, "camera.svg")
        qicon = icon if isinstance(icon, QIcon) else QIcon(icon)
        self._ph_icon.setPixmap(qicon.pixmap(36, 36))

    def set_image(self, img, update_resolution: bool = True) -> None:
        self._pixmap = _to_pixmap(img)
        if update_resolution:
            self._lbl_res.setText(f"{self._pixmap.width()} × {self._pixmap.height()}")
        self._stack.setCurrentIndex(1)
        self._area.setStyleSheet(self._IMAGE_CSS)
        self._img_label.set_source(self._pixmap)

    def has_image(self) -> bool:
        return self._pixmap is not None

    def clear_image(self) -> None:
        self._pixmap = None
        self._img_label.set_source(None)
        self._stack.setCurrentIndex(0)
        self._area.setStyleSheet(self._PLACEHOLDER_CSS)
