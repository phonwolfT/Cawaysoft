from typing import Optional, Tuple
from PyQt6.QtCore import QObject, pyqtSignal


class MockPLC(QObject):
    """Simulador de PLC Siemens para pruebas sin hardware físico."""

    status_changed = pyqtSignal(str, bool)
    sensor_triggered = pyqtSignal()

    def __init__(self, ip: str = "127.0.0.1", rack: int = 0, slot: int = 1):
        super().__init__()
        self.ip = ip
        self.rack = rack
        self.slot = slot
        self.is_connected = False
        self.last_error = ""

    def connect(
        self,
        ip: Optional[str] = None,
        rack: Optional[int] = None,
        slot: Optional[int] = None,
    ) -> Tuple[bool, str]:
        if ip is not None:
            self.ip = ip.strip() or self.ip
        if rack is not None:
            self.rack = int(rack)
        if slot is not None:
            self.slot = int(slot)
        self.is_connected = True
        msg = f"Simulación PLC conectada ({self.ip})"
        self.status_changed.emit(msg, True)
        return True, msg

    def disconnect(self) -> None:
        self.is_connected = False
        self.status_changed.emit("PLC Simulado Desconectado", False)

    def send_result(self, approved: bool) -> bool:
        estado = "APROBADA" if approved else "RECHAZADA"
        print(f"📡 [MockPLC] Señal enviada a máquina: Prenda {estado}")
        return True
