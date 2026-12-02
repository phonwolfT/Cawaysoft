from typing import Iterable, Optional

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox
)
from PyQt6.QtCore import Qt, pyqtSignal

from ..components.page_header import PageHeader
from ..components.section_card import SectionCard
from ..components.action_button import ActionButton
from ..components.option_selector import OptionSelector

_FIELD_CSS = """
    QLineEdit, QComboBox {
        background-color: #EFEFEF; border: none; border-radius: 8px;
        padding: 7px 10px; font-size: 12px; color: #111827; min-height: 18px;
    }
    QLineEdit:focus, QComboBox:focus { border: 1px solid #F97316; }
    QComboBox::drop-down { border: none; width: 24px; }
"""


def _row(label: str, widget: QWidget) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(12)
    lbl = QLabel(label)
    lbl.setFixedWidth(104)
    lbl.setStyleSheet("font-size: 12px; color: #111827; background: transparent;")
    row.addWidget(lbl)
    row.addWidget(widget, 1)
    return row


def _buttons(*buttons: ActionButton) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(8)
    for b in buttons:
        row.addWidget(b, 1)
    return row


def _status_html(text: str, ok: Optional[bool] = None) -> str:
    if ok is True:
        color = "#15803D"
    elif ok is False:
        color = "#DC2626"
    else:
        color = "#111827"
    return f"Estado: <b style='color:{color};'>{text}</b>"


class SettingsPage(QWidget):
    """Pantalla "Configuración": conexión de cámaras y PLC. Solo emite señales; la lógica va afuera.

    Señales: camera_source_changed(str), find_cameras_clicked, connect_camera_clicked,
    disconnect_camera_clicked, capture_mode_changed(str), get_params_clicked, set_params_clicked,
    plc_connect_clicked, plc_disconnect_clicked.
    """

    camera_source_changed = pyqtSignal(str)
    find_cameras_clicked = pyqtSignal()
    connect_camera_clicked = pyqtSignal()
    disconnect_camera_clicked = pyqtSignal()
    capture_mode_changed = pyqtSignal(str)
    get_params_clicked = pyqtSignal()
    set_params_clicked = pyqtSignal()
    plc_connect_clicked = pyqtSignal()
    plc_disconnect_clicked = pyqtSignal()

    SOURCES = ("Simulación", "Hikrobot GigE/USB")
    CAPTURE_MODES = ("Continua", "Por disparo")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(_FIELD_CSS)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)
        root.addWidget(PageHeader("Configuración", "Conexión de cámaras y PLC."))

        content = QWidget()
        content.setMinimumWidth(520)
        content.setMaximumWidth(620)
        c = QVBoxLayout(content)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(14)

        # ---- Cámara ----
        cam = SectionCard("Configuración de cámara")
        self.source = OptionSelector(self.SOURCES, selected=self.SOURCES[0])
        self.source.changed.connect(self.camera_source_changed.emit)
        cam.body.addLayout(_row("Origen", self.source))

        self.combo_cameras = QComboBox()
        cam.body.addLayout(_row("Cámaras", self.combo_cameras))

        self.btn_find = ActionButton("Encontrar", on_click=self.find_cameras_clicked.emit, variant="secondary")
        self.btn_connect = ActionButton("Conectar", on_click=self.connect_camera_clicked.emit)
        self.btn_disconnect = ActionButton("Desconectar", on_click=self.disconnect_camera_clicked.emit, variant="secondary")
        cam.body.addLayout(_buttons(self.btn_find, self.btn_connect, self.btn_disconnect))

        self.lbl_status = QLabel()
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setStyleSheet("font-size: 11px; color: #111827; background: transparent;")
        cam.body.addWidget(self.lbl_status)
        self.set_camera_status("Modo Simulación")

        self.capture_mode = OptionSelector(self.CAPTURE_MODES, selected=self.CAPTURE_MODES[1])
        self.capture_mode.changed.connect(self.capture_mode_changed.emit)
        cam.body.addLayout(_row("Captura", self.capture_mode))

        self.edit_exposure = QLineEdit("16667")
        self.edit_gain = QLineEdit("3.0")
        self.edit_gamma = QLineEdit("0.45")
        cam.body.addLayout(_row("Exposición (µs)", self.edit_exposure))
        cam.body.addLayout(_row("Ganancia (dB)", self.edit_gain))
        cam.body.addLayout(_row("Gamma", self.edit_gamma))
        self.btn_get_params = ActionButton("Obtener parámetros", on_click=self.get_params_clicked.emit, variant="secondary")
        self.btn_set_params = ActionButton("Ajustar parámetros", on_click=self.set_params_clicked.emit, variant="secondary")
        cam.body.addLayout(_buttons(self.btn_get_params, self.btn_set_params))
        c.addWidget(cam)

        # ---- PLC ----
        plc = SectionCard("Configuración de PLC")
        self.edit_ip = QLineEdit("192.168.0.3")
        self.edit_rack = QLineEdit("0")
        self.edit_slot = QLineEdit("1")
        plc.body.addLayout(_row("IP", self.edit_ip))
        plc.body.addLayout(_row("Rack", self.edit_rack))
        plc.body.addLayout(_row("Slot", self.edit_slot))
        self.btn_plc_connect = ActionButton("Conectar PLC", on_click=self.plc_connect_clicked.emit, variant="secondary")
        self.btn_plc_disconnect = ActionButton("Desconectar PLC", on_click=self.plc_disconnect_clicked.emit, variant="secondary")
        plc.body.addLayout(_buttons(self.btn_plc_connect, self.btn_plc_disconnect))

        self.lbl_plc_status = QLabel()
        self.lbl_plc_status.setWordWrap(True)
        self.lbl_plc_status.setStyleSheet("font-size: 11px; color: #111827; background: transparent;")
        plc.body.addWidget(self.lbl_plc_status)
        self.set_plc_status("Desconectado (Simulación activa)")
        c.addWidget(plc)

        root.addWidget(content, 0, Qt.AlignmentFlag.AlignLeft)
        root.addStretch()

    # ---- API pública -------------------------------------------------
    def current_source(self) -> str:
        return self.source.value() or self.SOURCES[0]

    def current_capture_mode(self) -> str:
        return self.capture_mode.value() or self.CAPTURE_MODES[1]

    def set_cameras(self, names: Iterable[str]) -> None:
        self.combo_cameras.clear()
        self.combo_cameras.addItems(list(names))

    def selected_camera_index(self) -> int:
        return self.combo_cameras.currentIndex()

    def set_camera_status(self, text: str, ok: Optional[bool] = None) -> None:
        self.lbl_status.setText(_status_html(text, ok=ok))

    def set_plc_status(self, text: str, ok: Optional[bool] = None) -> None:
        self.lbl_plc_status.setText(_status_html(text, ok=ok))

    def set_plc_busy(self, busy: bool) -> None:
        self.btn_plc_connect.setEnabled(not busy)
        self.btn_plc_disconnect.setEnabled(not busy)
        self.btn_plc_connect.setText("Conectando..." if busy else "Conectar PLC")

    def camera_params(self) -> dict:
        return {
            "exposicion": self.edit_exposure.text(),
            "ganancia": self.edit_gain.text(),
            "gamma": self.edit_gamma.text(),
        }

    def set_camera_params(self, exposicion=None, ganancia=None, gamma=None) -> None:
        if exposicion is not None:
            self.edit_exposure.setText(str(exposicion))
        if ganancia is not None:
            self.edit_gain.setText(str(ganancia))
        if gamma is not None:
            self.edit_gamma.setText(str(gamma))

    def plc_settings(self) -> dict:
        return {
            "ip": self.edit_ip.text().strip(),
            "rack": self.edit_rack.text().strip(),
            "slot": self.edit_slot.text().strip(),
        }
