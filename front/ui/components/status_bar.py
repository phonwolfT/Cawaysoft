from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel, QFrame
from PyQt6.QtCore import Qt

class HardwareStatusBar(QWidget):
    """Barra superior con indicadores LED de salud del sistema (Cámara, PLC, GPU, Modelos)."""

    def __init__(self):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 6, 16, 6)
        layout.setSpacing(16)

        # Título / Logo
        lbl_app = QLabel("CAWAYSOFT | INSPECCIÓN TEXTIL 4.0")
        lbl_app.setStyleSheet("font-weight: 900; font-size: 14px; color: #38BDF8; letter-spacing: 1px;")
        layout.addWidget(lbl_app)
        layout.addStretch()

        # Chips de estado con punto indicador
        self.chip_cam = self._create_chip("CÁMARA", False)
        self.chip_plc = self._create_chip("PLC SIEMENS", False)
        self.chip_gpu = self._create_chip("GPU", False)
        self.chip_models = self._create_chip("MODELOS IA", False)

        layout.addWidget(self.chip_cam)
        layout.addWidget(self.chip_plc)
        layout.addWidget(self.chip_gpu)
        layout.addWidget(self.chip_models)

    def _create_chip(self, label: str, active: bool) -> QFrame:
        chip = QFrame()
        chip.setProperty("card", "true")
        chip.setStyleSheet("background-color: #101626; border-radius: 12px; padding: 2px 8px;")
        chip_layout = QHBoxLayout(chip)
        chip_layout.setContentsMargins(6, 2, 6, 2)
        chip_layout.setSpacing(6)

        dot = QLabel("●")
        color = "#10B981" if active else "#64748B"
        dot.setStyleSheet(f"color: {color}; font-size: 12px;")

        txt = QLabel(label)
        txt.setStyleSheet("font-size: 11px; font-weight: bold; color: #94A3B8;")

        chip_layout.addWidget(dot)
        chip_layout.addWidget(txt)
        chip.dot = dot
        chip.txt = txt
        return chip

    def set_camera_status(self, connected: bool, name: str = "CÁMARA"):
        color = "#10B981" if connected else "#EF4444"
        self.chip_cam.dot.setStyleSheet(f"color: {color}; font-size: 12px;")
        self.chip_cam.txt.setText(name)

    def set_plc_status(self, connected: bool):
        color = "#10B981" if connected else "#64748B"
        self.chip_plc.dot.setStyleSheet(f"color: {color}; font-size: 12px;")

    def set_gpu_status(self, available: bool, name: str = "GPU"):
        color = "#10B981" if available else "#F59E0B"
        self.chip_gpu.dot.setStyleSheet(f"color: {color}; font-size: 12px;")
        self.chip_gpu.txt.setText(name if available else "CPU MODO")

    def set_models_status(self, loaded: bool):
        color = "#10B981" if loaded else "#EF4444"
        self.chip_models.dot.setStyleSheet(f"color: {color}; font-size: 12px;")
