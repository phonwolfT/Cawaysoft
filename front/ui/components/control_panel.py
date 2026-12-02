from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, QFrame, QRadioButton, QButtonGroup
)
from PyQt6.QtCore import pyqtSignal, Qt

class ControlPanel(QWidget):
    """Panel de control de máquina: selección de producto, modo de cámara y disparo."""

    trigger_clicked = pyqtSignal()
    stream_toggled = pyqtSignal(bool)
    camera_mode_changed = pyqtSignal(str) # "hik" o "mock"
    settings_changed = pyqtSignal(str, str) # (genero, talla)

    def __init__(self, genders: list, sizes: list):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # 1. Caja de Estado de Inspección (Grande, llamativa)
        self.status_box = QFrame()
        self.status_box.setProperty("card", "true")
        self.status_box.setStyleSheet("background-color: #101626; border: 2px solid #334155;")
        status_layout = QVBoxLayout(self.status_box)
        status_layout.setContentsMargins(16, 12, 16, 12)
        status_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_status_title = QLabel("ESTADO DE PRENDA")
        self.lbl_status_title.setStyleSheet("font-size: 11px; font-weight: bold; color: #64748B; letter-spacing: 2px;")
        
        self.lbl_status_val = QLabel("EN ESPERA")
        self.lbl_status_val.setStyleSheet("font-size: 26px; font-weight: 900; color: #94A3B8;")

        self.lbl_defects_summary = QLabel("Huecos: 0 | Puntos Corridos: 0")
        self.lbl_defects_summary.setStyleSheet("font-size: 12px; color: #94A3B8; margin-top: 4px;")

        status_layout.addWidget(self.lbl_status_title, alignment=Qt.AlignmentFlag.AlignCenter)
        status_layout.addWidget(self.lbl_status_val, alignment=Qt.AlignmentFlag.AlignCenter)
        status_layout.addWidget(self.lbl_defects_summary, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_box)

        # 2. Selección de Prenda
        config_box = QFrame()
        config_box.setProperty("card", "true")
        config_layout = QVBoxLayout(config_box)
        config_layout.setSpacing(8)

        lbl_config = QLabel("ESPECIFICACIÓN DE PRODUCCIÓN")
        lbl_config.setStyleSheet("font-weight: bold; color: #38BDF8; font-size: 11px;")
        config_layout.addWidget(lbl_config)

        row_gender = QHBoxLayout()
        row_gender.addWidget(QLabel("Género:"))
        self.combo_gender = QComboBox()
        self.combo_gender.addItems(genders)
        row_gender.addWidget(self.combo_gender, stretch=1)
        config_layout.addLayout(row_gender)

        row_size = QHBoxLayout()
        row_size.addWidget(QLabel("Talla:"))
        self.combo_size = QComboBox()
        self.combo_size.addItems(sizes)
        row_size.addWidget(self.combo_size, stretch=1)
        config_layout.addLayout(row_size)

        self.combo_gender.currentIndexChanged.connect(self._emit_settings)
        self.combo_size.currentIndexChanged.connect(self._emit_settings)

        layout.addWidget(config_box)

        # 3. Selección de Origen de Cámara
        cam_box = QFrame()
        cam_box.setProperty("card", "true")
        cam_layout = QVBoxLayout(cam_box)
        cam_layout.setSpacing(6)

        lbl_cam = QLabel("ORIGEN DE CÁMARA")
        lbl_cam.setStyleSheet("font-weight: bold; color: #38BDF8; font-size: 11px;")
        cam_layout.addWidget(lbl_cam)

        row_radios = QHBoxLayout()
        self.radio_mock = QRadioButton("Simulación (Dev)")
        self.radio_mock.setChecked(True)
        self.radio_hik = QRadioButton("Hikrobot GigE/USB")

        self.btn_group = QButtonGroup(self)
        self.btn_group.addButton(self.radio_mock)
        self.btn_group.addButton(self.radio_hik)

        self.radio_mock.toggled.connect(lambda chk: self.camera_mode_changed.emit("mock") if chk else None)
        self.radio_hik.toggled.connect(lambda chk: self.camera_mode_changed.emit("hik") if chk else None)

        row_radios.addWidget(self.radio_mock)
        row_radios.addWidget(self.radio_hik)
        cam_layout.addLayout(row_radios)
        layout.addWidget(cam_box)

        # 4. Botones de Acción de Máquina
        actions_box = QVBoxLayout()
        actions_box.setSpacing(8)

        self.btn_trigger = QPushButton("⚡ DISPARAR INSPECCIÓN")
        self.btn_trigger.setProperty("primary", "true")
        self.btn_trigger.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_trigger.clicked.connect(self.trigger_clicked.emit)

        self.btn_stream = QPushButton("▶ INICIAR VIDEO")
        self.btn_stream.setCheckable(True)
        self.btn_stream.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stream.toggled.connect(self._handle_stream_toggle)

        actions_box.addWidget(self.btn_trigger)
        actions_box.addWidget(self.btn_stream)
        layout.addLayout(actions_box)

        layout.addStretch()

    def _handle_stream_toggle(self, checked: bool):
        if checked:
            self.btn_stream.setText("⏹ DETENER VIDEO")
            self.btn_stream.setStyleSheet("background-color: #334155; color: #38BDF8;")
        else:
            self.btn_stream.setText("▶ INICIAR VIDEO")
            self.btn_stream.setStyleSheet("")
        self.stream_toggled.emit(checked)

    def _emit_settings(self):
        g = self.combo_gender.currentText()
        s = self.combo_size.currentText()
        self.settings_changed.emit(g, s)

    def set_result(self, status: str, color: str, huecos: int, corridos: int):
        self.lbl_status_val.setText(status)
        self.lbl_status_val.setStyleSheet(f"font-size: 26px; font-weight: 900; color: {color};")
        self.status_box.setStyleSheet(f"background-color: #101626; border: 2px solid {color}; border-radius: 12px;")
        self.lbl_defects_summary.setText(f"Huecos: {huecos} | Puntos Corridos: {corridos}")
