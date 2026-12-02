from threading import Lock
from typing import Optional, Tuple
from PyQt6.QtCore import QObject, pyqtSignal

try:
    import snap7
    from snap7.util import set_bool
    SNAP7_AVAILABLE = True
except ImportError:
    SNAP7_AVAILABLE = False


class PLCClient(QObject):
    """Cliente de comunicación industrial con PLC Siemens (S7 / LOGO!) vía Ethernet."""

    status_changed = pyqtSignal(str, bool)  # (mensaje, conectado_bool)
    sensor_triggered = pyqtSignal()

    def __init__(
        self,
        ip: str = "192.168.0.3",
        rack: int = 0,
        slot: int = 1,
        local_tsap: int = 0x1000,
        remote_tsap: int = 0x2000,
    ):
        super().__init__()
        self.ip = ip
        self.rack = rack
        self.slot = slot
        self.local_tsap = local_tsap
        self.remote_tsap = remote_tsap
        self.client = None
        self.is_connected = False
        self.last_error = ""
        self._lock = Lock()

    def connect(
        self,
        ip: Optional[str] = None,
        rack: Optional[int] = None,
        slot: Optional[int] = None,
    ) -> Tuple[bool, str]:
        if not SNAP7_AVAILABLE:
            msg = "Librería python-snap7 no instalada"
            self.last_error = msg
            self.status_changed.emit(msg, False)
            return False, msg

        if ip is not None:
            self.ip = ip.strip()
        if rack is not None:
            self.rack = int(rack)
        if slot is not None:
            self.slot = int(slot)

        if not self.ip:
            msg = "IP de PLC inválida"
            self.last_error = msg
            self.status_changed.emit(msg, False)
            return False, msg

        with self._lock:
            if self.client is not None:
                try:
                    if self.client.get_connected():
                        self.client.disconnect()
                except Exception:
                    pass
            self.client = snap7.client.Client()
            self.is_connected = False

            try:
                self.client.connect(self.ip, self.rack, self.slot)
                if self.client.get_connected():
                    self.is_connected = True
                    self.last_error = ""
                    msg = f"Conectado ({self.ip} · R{self.rack}/S{self.slot})"
                    self.status_changed.emit(msg, True)
                    return True, msg
                msg = f"No se pudo conectar al PLC ({self.ip})"
                self.last_error = msg
                self.status_changed.emit(msg, False)
                return False, msg
            except Exception as e:
                self.is_connected = False
                msg = f"Error PLC ({self.ip}): {e}"
                self.last_error = msg
                self.status_changed.emit(msg, False)
                return False, msg

    def disconnect(self) -> None:
        with self._lock:
            if self.client is not None:
                try:
                    if self.client.get_connected():
                        self.client.disconnect()
                except Exception:
                    pass
            self.is_connected = False
        self.status_changed.emit("Desconectado", False)

    def send_result(self, approved: bool) -> bool:
        """Escribe la señal de pieza aprobada o rechazada en el bloque de memoria del PLC."""
        with self._lock:
            if not self.is_connected or not self.client:
                return False
            try:
                # DB1, byte 0, bit 0 = Aprobado, bit 1 = Rechazado
                data = bytearray(1)
                set_bool(data, 0, 0, approved)
                set_bool(data, 0, 1, not approved)
                self.client.db_write(1, 0, data)
                return True
            except Exception as e:
                self.last_error = str(e)
                print(f"⚠️ [PLCClient] Error enviando resultado: {e}")
                return False
