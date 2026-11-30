import cv2
import numpy as np
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QHBoxLayout, QFrame
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtCore import Qt

class CameraViewer(QWidget):
    """Visor de video de alto rendimiento con relación de aspecto preservada y HUD."""

    def __init__(self, title: str = "CÁMARA EN VIVO"):
        super().__init__()
        self.title_text = title
        self.last_frame = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # Barra superior del visor (HUD)
        hud_bar = QHBoxLayout()
        hud_bar.setContentsMargins(4, 2, 4, 2)
        
        self.lbl_title = QLabel(self.title_text)
        self.lbl_title.setStyleSheet("font-weight: bold; color: #38BDF8; font-size: 12px;")
        
        self.lbl_res = QLabel("0 x 0")
        self.lbl_res.setStyleSheet("color: #64748B; font-size: 11px;")
        
        hud_bar.addWidget(self.lbl_title)
        hud_bar.addStretch()
        hud_bar.addWidget(self.lbl_res)
        layout.addLayout(hud_bar)

        # Contenedor del marco de video
        self.frame_container = QFrame()
        self.frame_container.setProperty("card", "true")
        self.frame_container.setStyleSheet("background-color: #060911; border-radius: 8px;")
        
        container_layout = QVBoxLayout(self.frame_container)
        container_layout.setContentsMargins(2, 2, 2, 2)

        self.video_label = QLabel()
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumSize(480, 320)
        self.video_label.setStyleSheet("background-color: transparent;")
        
        container_layout.addWidget(self.video_label)
        layout.addWidget(self.frame_container, stretch=1)

    def update_frame(self, cv_img: np.ndarray):
        """Recibe una imagen BGR de OpenCV y la proyecta escalada sin retrasos."""
        if cv_img is None:
            return
        self.last_frame = cv_img
        h, w, ch = cv_img.shape
        self.lbl_res.setText(f"{w} x {h}")

        # Conversión directa BGR -> RGB -> QImage
        rgb_img = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
        bytes_per_line = ch * w
        q_img = QImage(rgb_img.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
        
        pixmap = QPixmap.fromImage(q_img)
        # Escalar con suavizado preservando aspect ratio
        scaled = pixmap.scaled(
            self.video_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.video_label.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.last_frame is not None:
            self.update_frame(self.last_frame)
