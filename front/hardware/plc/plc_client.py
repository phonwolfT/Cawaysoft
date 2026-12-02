import time
from typing import Tuple
from PyQt6.QtCore import QObject, pyqtSignal, QThread

try:
    import snap7
    from snap7.util import set_bool, get_bool
    SNAP7_AVAILABLE = True
except ImportError:
    SNAP7_AVAILABLE = False

class PLCClient(QObject):
    """Cliente de comunicación industrial con PLC Siemens (LOGO! o S7) vía Ethernet."""

    status_changed = pyqtSignal(str, bool)  # (mensaje, conectado_bool)
    sensor_triggered = pyqtSignal()

    def __init__(self, ip: str = "192.168.0.3", rack: int = 0, slot: int = 1, local_tsap: int = 0x1000, remote_tsap: int = 0x2000):
        super().__init__()
        self.ip = ip
        self.rack = rack
        self.slot = slot
        self.local_tsap = local_tsap
        self.remote_tsap = remote_tsap
        self.client = None
        self.is_connected = False

    def connect(self) -> Tuple[bool, str]:
        if not SNAP7_AVAILABLE:
            msg = "Librería snap7 no instalada"
            self.status_changed.emit(msg, False)
            return False, msg

        if self.client is None:
            self.client = snap7.client.Client()

        try:
            self.client.set_connection_params(self.ip, self.local_tsap, self.remote_tsap)
            self.client.connect(self.ip, self.rack, self.slot)
            if self.client.get_connected():
                self.is_connected = True
                msg = f"PLC Siemens conectado en {self.ip}"
                self.status_changed.emit(msg, True)
                return True, msg
            else:
                msg = "No se pudo conectar al PLC"
                self.status_changed.emit(msg, False)
                return False, msg
        except Exception as e:
            msg = f"Error PLC: {e}"
            self.status_changed.emit(msg, False)
            return False, msg

    def disconnect(self):
        if self.client and self.client.get_connected():
            try:
                self.client.disconnect()
            except Exception:
                pass
        self.is_connected = False
        self.status_changed.emit("PLC Desconectado", False)

    def send_result(self, approved: bool):
        """Escribe la señal de pieza aprobada o rechazada en el bloque de memoria del PLC."""
        if not self.is_connected or not self.client:
            return
        try:
            # Ejemplo: DB1, byte 0, bit 0 = Aprobado, bit 1 = Rechazado
            data = bytearray(1)
            set_bool(data, 0, 0, approved)
            set_bool(data, 0, 1, not approved)
            self.client.db_write(1, 0, data)
        except Exception as e:
            print(f"⚠️ [PLCClient] Error enviando resultado: {e}")
