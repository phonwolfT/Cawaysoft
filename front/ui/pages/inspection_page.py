from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel
from PyQt6.QtCore import Qt, pyqtSignal

from ..components.page_header import PageHeader
from ..components.stat_card import StatCard
from ..components.capture_card import CaptureCard
from ..components.inspection_side_panel import InspectionSidePanel


def _pill_style(bg: str, fg: str, border: str) -> str:
    return (
        f"background-color: {bg}; color: {fg}; border: 1px solid {border}; "
        "border-radius: 10px; padding: 5px 12px; font-size: 12px; font-weight: 700;"
    )


class InspectionPage(QWidget):
    """Pantalla "Inspección": estado de hardware, contadores, fotos frontal/posterior lado a lado y panel de disparo."""

    _SUBTITLE = "Toma la foto frontal y posterior, elige género y talla, y dispara la inspección."

    capture_front_clicked = pyqtSignal()
    capture_back_clicked = pyqtSignal()
    shoot_clicked = pyqtSignal()
    view_garment_requested = pyqtSignal(dict)
    inspection_reset = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._last_garment = None
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(12)

        top_bar = QHBoxLayout()
        top_bar.setSpacing(12)
        self._header = PageHeader("Inspección", self._SUBTITLE)
        top_bar.addWidget(self._header, 1)

        hw_pills = QHBoxLayout()
        hw_pills.setSpacing(8)
        self._lbl_cam_badge = QLabel("⚠ MODO SIMULACIÓN · fotos de prueba")
        self._lbl_cam_badge.setStyleSheet(_pill_style("#FEF3C7", "#92400E", "#F59E0B"))
        self._lbl_plc_badge = QLabel("PLC: Simulación")
        self._lbl_plc_badge.setStyleSheet(_pill_style("#F3F4F6", "#374151", "#D1D5DB"))
        hw_pills.addWidget(self._lbl_cam_badge)
        hw_pills.addWidget(self._lbl_plc_badge)
        top_bar.addLayout(hw_pills, 0)
        root.addLayout(top_bar)

        body = QHBoxLayout()
        body.setSpacing(16)

        center = QVBoxLayout()
        center.setSpacing(12)
        stats = QHBoxLayout()
        stats.setSpacing(12)
        self.card_total = StatCard("Total", 0, accent="#F97316")
        self.card_ok = StatCard("Aprobadas", 0, accent="#111111")
        self.card_review = StatCard("Revisión", 0, accent="#F97316")
        self.card_fail = StatCard("Rechazadas", 0, accent="#F97316")
        for c in (self.card_total, self.card_ok, self.card_review, self.card_fail):
            stats.addWidget(c)
        center.addLayout(stats)

        # Fotos frontal y posterior lado a lado para evitar scroll en pantallas industriales
        photos_row = QHBoxLayout()
        photos_row.setSpacing(12)
        self.card_front = CaptureCard(
            "Cara 1: vista frontal (delantera)",
            "4096 × 2160",
            button_text="Tomar foto frontal",
            on_click=self.capture_front_clicked.emit,
            min_height=340,
        )
        self.card_back = CaptureCard(
            "Cara 2: vista posterior (trasera)",
            "4096 × 2160",
            button_text="Tomar foto posterior",
            on_click=self.capture_back_clicked.emit,
            min_height=340,
        )
        photos_row.addWidget(self.card_front, 1)
        photos_row.addWidget(self.card_back, 1)
        center.addLayout(photos_row, 1)
        body.addLayout(center, 1)

        self.panel = InspectionSidePanel()
        self.panel.shoot_clicked.connect(self.shoot_clicked.emit)
        self.panel.view_detail_clicked.connect(self._on_view_detail_clicked)
        self.panel.reset_clicked.connect(lambda: self.reset_inspection(clear_spec=False))
        side = QWidget()
        side.setFixedWidth(380)
        side_l = QVBoxLayout(side)
        side_l.setContentsMargins(0, 0, 0, 0)
        side_l.addWidget(self.panel)
        body.addWidget(side, 0, Qt.AlignmentFlag.AlignTop)

        root.addLayout(body, 1)

    def _sync_photos(self) -> None:
        self.panel.set_photos(self.card_front.has_image(), self.card_back.has_image())

    def set_front_image(self, img) -> None:
        self.card_front.set_image(img)
        self._sync_photos()

    def set_back_image(self, img) -> None:
        self.card_back.set_image(img)
        self._sync_photos()

    def clear_images(self) -> None:
        self.card_front.clear_image()
        self.card_back.clear_image()
        self._sync_photos()

    def set_counts(self, total: int, ok: int, review: int, fail: int) -> None:
        self.card_total.set_value(total)
        self.card_ok.set_value(ok)
        self.card_review.set_value(review)
        self.card_fail.set_value(fail)

    def set_hardware_status(
        self,
        is_simulation: bool,
        camera_connected: bool,
        camera_text: str,
        plc_connected: bool,
        plc_text: str,
    ) -> None:
        """Muestra de forma permanente si la máquina está en Simulación o con Hardware real."""
        if is_simulation:
            self._lbl_cam_badge.setText("⚠ MODO SIMULACIÓN · fotos de prueba")
            self._lbl_cam_badge.setStyleSheet(_pill_style("#FEF3C7", "#92400E", "#F59E0B"))
        elif camera_connected:
            self._lbl_cam_badge.setText(f"● {camera_text}")
            self._lbl_cam_badge.setStyleSheet(_pill_style("#DCFCE7", "#166534", "#22C55E"))
        else:
            self._lbl_cam_badge.setText(f"● {camera_text}")
            self._lbl_cam_badge.setStyleSheet(_pill_style("#FEE2E2", "#991B1B", "#EF4444"))

        if plc_connected:
            self._lbl_plc_badge.setText(f"● {plc_text}")
            self._lbl_plc_badge.setStyleSheet(_pill_style("#DCFCE7", "#166534", "#22C55E"))
        elif is_simulation:
            self._lbl_plc_badge.setText(plc_text)
            self._lbl_plc_badge.setStyleSheet(_pill_style("#F3F4F6", "#374151", "#D1D5DB"))
        else:
            self._lbl_plc_badge.setText(f"● {plc_text}")
            self._lbl_plc_badge.setStyleSheet(_pill_style("#FEE2E2", "#991B1B", "#EF4444"))

        # Con PLC conectado, el disparo automático controla ambas capturas y el volteo:
        # ocultamos los botones manuales individuales para simplificar la operación.
        if self.card_front.button is not None:
            self.card_front.button.setVisible(not plc_connected)
        if self.card_back.button is not None:
            self.card_back.button.setVisible(not plc_connected)
        self.panel.set_auto_plc_mode(plc_connected)

    def set_busy(self, busy: bool, message: str = "", button_text: str = "Analizando...") -> None:
        if self.card_front.button is not None:
            self.card_front.button.setEnabled(not busy)
        if self.card_back.button is not None:
            self.card_back.button.setEnabled(not busy)
        self.panel.set_busy(busy, message, button_text=button_text)

    def set_last_garment(self, garment: dict) -> None:
        """Guarda la última prenda inspeccionada y habilita el acceso directo a su detalle."""
        self._last_garment = garment
        code = garment.get("id", "") if isinstance(garment, dict) else ""
        self.panel.set_detail_garment(code or None)

    def clear_last_garment(self) -> None:
        self._last_garment = None
        self.panel.set_detail_garment(None)

    def reset_inspection(self, clear_spec: bool = False) -> None:
        """Limpia fotos, resultado, tabla de medidas y acceso a detalle para una nueva prenda."""
        self.clear_images()
        self._last_garment = None
        self.panel.reset_result()
        if clear_spec:
            self.panel.spec.clear()
        self.inspection_reset.emit()

    def _on_view_detail_clicked(self) -> None:
        if self._last_garment:
            garment = self._last_garment
            self.reset_inspection(clear_spec=False)
            self.view_garment_requested.emit(garment)

    def set_context(self, empresa: str, lote: str) -> None:
        """Muestra de qué empresa y lote es la inspección en curso."""
        self._header.set_title(f"Inspección · {lote}")
        self._header.set_subtitle(f"{empresa} · {self._SUBTITLE}")
