from PyQt6.QtCore import QObject, pyqtSignal

class MockPLC(QObject):
    """Simulador de PLC Siemens para pruebas sin hardware físico."""

    status_changed = pyqtSignal(str, bool)
    sensor_triggered = pyqtSignal()

    def __init__(self, ip: str = "127.0.0.1"):
        super().__init__()
        self.ip = ip
        self.is_connected = False

    def connect(self):
        self.is_connected = True
        self.status_changed.emit(f"PLC Siemens Simulado Conectado ({self.ip})", True)
        return True, "Simulación PLC lista"

    def disconnect(self):
        self.is_connected = False
        self.status_changed.emit("PLC Simulado Desconectado", False)

    def send_result(self, approved: bool):
        estado = "APROBADA" if approved else "RECHAZADA"
        print(f"📡 [MockPLC] Señal enviada a máquina: Prenda {estado}")
