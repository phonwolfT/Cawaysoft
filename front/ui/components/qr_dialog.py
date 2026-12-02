import shutil
from pathlib import Path

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QFileDialog, QApplication)
from PyQt6.QtGui import QPixmap, QDesktopServices
from PyQt6.QtCore import Qt, QUrl

from .action_button import ActionButton


class QRPreviewDialog(QDialog):
    """Modal compacto para ver, copiar el link o descargar en PNG el QR de una prenda (o del lote)."""

    _STYLE = """
        QDialog { background-color: #FFFFFF; }
        QLabel { background: transparent; color: #4B5563; font-size: 12px; }
        QLabel#Title { color: #111827; font-size: 16px; font-weight: 700; }
        QLabel#Serial { color: #F97316; font-size: 13px; font-weight: 700; }
        QLabel#LinkBox {
            background-color: #F3F4F6; border: 1px solid #E5E7EB; border-radius: 8px;
            padding: 7px 10px; color: #111827; font-size: 11px;
        }
    """

    def __init__(self, title: str, serial_text: str, qr_png_path: str,
                 qr_url: str, pdf_path: str = "", parent=None):
        super().__init__(parent)
        self._qr_png_path = qr_png_path
        self._qr_url = qr_url
        self._pdf_path = pdf_path
        self._serial = serial_text

        self.setWindowTitle(title)
        self.setModal(True)
        self.setFixedWidth(380)
        self.setStyleSheet(self._STYLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(10)

        lbl_title = QLabel(title)
        lbl_title.setObjectName("Title")
        lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(lbl_title)

        lbl_serial = QLabel(f"Código estampado: {serial_text}")
        lbl_serial.setObjectName("Serial")
        lbl_serial.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(lbl_serial)

        self._img_lbl = QLabel()
        self._img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img_lbl.setFixedSize(210, 210)
        self._img_lbl.setStyleSheet("background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 12px; padding: 8px;")
        if qr_png_path and Path(qr_png_path).exists():
            pix = QPixmap(qr_png_path).scaled(
                190, 190, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation
            )
            self._img_lbl.setPixmap(pix)
        root.addWidget(self._img_lbl, 0, Qt.AlignmentFlag.AlignCenter)

        lbl_link = QLabel(qr_url)
        lbl_link.setObjectName("LinkBox")
        lbl_link.setWordWrap(True)
        lbl_link.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        root.addWidget(lbl_link)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        self._btn_copy = ActionButton("Copiar link", on_click=self._copy_link, variant="secondary")
        if pdf_path and Path(pdf_path).exists():
            btns.addWidget(ActionButton("Abrir PDF", on_click=self._open_pdf, variant="secondary"))
        btns.addWidget(self._btn_copy)
        btns.addWidget(ActionButton("Descargar QR", on_click=self._download_qr, variant="primary"))
        root.addLayout(btns)

    def _copy_link(self) -> None:
        QApplication.clipboard().setText(self._qr_url)
        self._btn_copy.set_text("¡Copiado!")

    def _open_pdf(self) -> None:
        if self._pdf_path and Path(self._pdf_path).exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._pdf_path))

    def _download_qr(self) -> None:
        if not (self._qr_png_path and Path(self._qr_png_path).exists()):
            return
        default_name = f"QR_{self._serial}.png"
        dest, _ = QFileDialog.getSaveFileName(self, "Guardar imagen QR", default_name, "Imagen PNG (*.png)")
        if dest:
            shutil.copyfile(self._qr_png_path, dest)
