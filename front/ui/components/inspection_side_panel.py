from typing import Optional

from PyQt6.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QStackedLayout
)
from PyQt6.QtCore import Qt, pyqtSignal

from .status_ring import StatusRing, CircleCounter
from .production_spec_card import ProductionSpecCard
from .action_button import ActionButton
from .measurements_table import MeasurementsTable


class InspectionSidePanel(QWidget):
    """Columna derecha de Inspección: estado, contadores, género/talla, disparo y resultados.

    El botón "Disparar inspección" solo se habilita cuando están tomadas las dos
    fotos y elegidos género y talla; si no, muestra qué falta.

        panel.set_photos(frontal=True, posterior=False)   # llamar al tomar/borrar fotos
        panel.shoot_clicked.connect(...)
        panel.gender(), panel.size()
        panel.set_result("Aprobado", "#10B981", huecos=0, corridos=0)
        panel.update_measurements(details, metrics_f, metrics_p)
    """

    shoot_clicked = pyqtSignal()
    selection_changed = pyqtSignal()
    view_detail_clicked = pyqtSignal()
    reset_clicked = pyqtSignal()

    _CARD_CSS = "QFrame#{n} {{ background-color: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 14px; }}"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._frontal_ok = False
        self._posterior_ok = False
        self._has_result = False
        self._garment_code: Optional[str] = None
        self._busy = False
        self._auto_plc_mode = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # 1) Estado + contadores
        top = QFrame()
        top.setObjectName("StatusCard")
        top.setStyleSheet(self._CARD_CSS.format(n="StatusCard"))
        top_l = QHBoxLayout(top)
        top_l.setContentsMargins(16, 14, 16, 14)
        self.ring = StatusRing()
        self.counter_holes = CircleCounter("Huecos")
        self.counter_stitches = CircleCounter("Puntos corridos")
        top_l.addWidget(self.ring)
        top_l.addStretch()
        top_l.addWidget(self.counter_holes)
        top_l.addWidget(self.counter_stitches)
        root.addWidget(top)

        # 2) Género y talla
        self.spec = ProductionSpecCard()
        self.spec.selection_changed.connect(self._refresh)
        self.spec.selection_changed.connect(self.selection_changed.emit)
        root.addWidget(self.spec)

        # 3) Botón de disparo + aviso + acceso rápido al detalle de la prenda inspeccionada
        self.btn_shoot = ActionButton("Disparar inspección", on_click=self.shoot_clicked.emit)
        self.lbl_hint = QLabel()
        self.lbl_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setStyleSheet("font-size: 12px; color: #374151; background: transparent;")
        self.btn_view_detail = ActionButton(
            "Ver detalles",
            on_click=self.view_detail_clicked.emit,
            variant="primary",
        )
        self.btn_view_detail.setVisible(False)
        self.btn_new_garment = ActionButton(
            "Nueva prenda",
            on_click=self.reset_clicked.emit,
            variant="secondary",
        )
        self.btn_new_garment.setVisible(False)
        root.addWidget(self.btn_shoot)
        root.addWidget(self.lbl_hint)
        root.addWidget(self.btn_view_detail)
        root.addWidget(self.btn_new_garment)

        # 4) Resultados (tabla existente, con tema claro)
        results = QFrame()
        results.setObjectName("ResultsCard")
        results.setStyleSheet(self._CARD_CSS.format(n="ResultsCard"))
        res_l = QVBoxLayout(results)
        res_l.setContentsMargins(10, 8, 10, 8)
        self.table = MeasurementsTable()
        self.table.apply_light_theme()
        self.lbl_empty = QLabel("Sin resultados todavía.")
        self.lbl_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_empty.setStyleSheet("font-size: 11px; color: #4B5563; background: transparent; padding: 18px;")
        res_l.addWidget(self.table)
        res_l.addWidget(self.lbl_empty)
        self.table.table.setVisible(False)
        root.addWidget(results, 1)

        self._refresh()

    # ---- API pública -------------------------------------------------
    def gender(self) -> Optional[str]:
        return self.spec.gender()

    def size(self) -> Optional[str]:
        return self.spec.size()

    def set_photos(self, frontal: bool, posterior: bool) -> None:
        self._frontal_ok, self._posterior_ok = frontal, posterior
        self._refresh()

    def set_auto_plc_mode(self, enabled: bool) -> None:
        """Cuando el PLC está conectado, basta elegir género y talla para disparar el ciclo completo."""
        self._auto_plc_mode = bool(enabled)
        self._refresh()

    def is_ready(self) -> bool:
        if self._auto_plc_mode:
            return self.spec.is_complete()
        return self._frontal_ok and self._posterior_ok and self.spec.is_complete()

    def set_result(self, status: str, color: str = None, huecos: int = 0, corridos: int = 0) -> None:
        self.ring.set_status(status, color)
        self.counter_holes.set_value(huecos)
        self.counter_stitches.set_value(corridos)
        self._has_result = (status != "En espera")
        self._sync_action_buttons()

    def reset_result(self) -> None:
        self._has_result = False
        self._garment_code = None
        self.set_result("En espera")
        self.update_measurements({})
        self.set_detail_garment(None)
        self._refresh()

    def set_detail_garment(self, garment_code: Optional[str]) -> None:
        """Muestra u oculta el botón para ir directamente al detalle de la prenda inspeccionada."""
        self._garment_code = garment_code or None
        self.btn_view_detail.setText("Ver detalles")
        self.btn_view_detail.setToolTip(
            f"Abrir detalle de prenda {garment_code}" if garment_code else ""
        )
        self._sync_action_buttons()

    def update_measurements(self, details: dict, metrics_frontal: dict = None, metrics_posterior: dict = None) -> None:
        self.table.update_measurements(details, metrics_frontal, metrics_posterior)
        has_rows = bool(details)
        self.table.table.setVisible(has_rows)
        self.lbl_empty.setVisible(not has_rows)

    def set_busy(self, busy: bool, message: str = "", button_text: str = "Analizando...") -> None:
        """Bloquea controles y muestra progreso mientras corre el análisis o el volteo de cama."""
        self._busy = busy
        self.spec.setEnabled(not busy)
        self.btn_view_detail.setEnabled(not busy)
        self.btn_new_garment.setEnabled(not busy)
        if busy:
            self.btn_shoot.setVisible(True)
            self.btn_shoot.setEnabled(False)
            self.btn_shoot.setText(button_text)
            self.btn_view_detail.setVisible(False)
            self.btn_new_garment.setVisible(False)
            self.lbl_hint.setVisible(True)
            self.lbl_hint.setText(message or "Analizando prenda...")
        else:
            self.btn_shoot.setText("Disparar inspección")
            self._refresh()

    # ---- interno -----------------------------------------------------
    def _sync_action_buttons(self) -> None:
        if self._busy:
            return
        inspected = self._has_result or bool(self._garment_code)
        self.btn_shoot.setVisible(not inspected)
        self.lbl_hint.setVisible(not inspected)
        self.btn_view_detail.setVisible(inspected and bool(self._garment_code))
        self.btn_new_garment.setVisible(inspected)

    def _refresh(self) -> None:
        if self._busy:
            return
        ready = self.is_ready()
        self.btn_shoot.setEnabled(ready)
        if ready:
            if self._auto_plc_mode:
                self.lbl_hint.setText("Todo listo · Disparar ejecuta foto frontal, volteo PLC, posterior y análisis.")
            else:
                self.lbl_hint.setText("Todo listo para inspeccionar.")
            self._sync_action_buttons()
            return

        parts = []
        if not self._auto_plc_mode:
            if not self._frontal_ok and not self._posterior_ok:
                parts.append("tomar la foto frontal y posterior")
            elif not self._frontal_ok:
                parts.append("tomar la foto frontal")
            elif not self._posterior_ok:
                parts.append("tomar la foto posterior")

        missing_sel = []
        if self.spec.gender() is None:
            missing_sel.append("género")
        if self.spec.size() is None:
            missing_sel.append("talla")
        if missing_sel:
            parts.append("seleccionar " + " y ".join(missing_sel))

        self.lbl_hint.setText("Falta " + " y ".join(parts) + ".")
        self._sync_action_buttons()
