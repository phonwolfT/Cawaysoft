import time
from threading import Lock
from typing import Optional, Tuple
from PyQt6.QtCore import QObject, pyqtSignal

try:
    import snap7
    from snap7.util import get_bool, set_bool
    SNAP7_AVAILABLE = True
except ImportError:
    SNAP7_AVAILABLE = False


class PLCClient(QObject):
    """Cliente de comunicación industrial con PLC Siemens LOGO! / S7 vía Ethernet (python-snap7).

    Memoria VM en Siemens LOGO! se lee y escribe como DB 1:
      - VM0.0 (PLC -> PC): Ordena tomar 1.ª foto (frontal). La PC lo resetea a False.
      - VM0.1 (PC -> PLC): La PC ordena voltear la cama tras la 1.ª foto.
      - VM0.2 (PLC -> PC): El PLC avisa que ya volteó la prenda y dispara la 2.ª foto (posterior).
      - VM0.3 (PC -> PLC): La PC avisa fin de ciclo tras la 2.ª foto.
    """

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
                self.client.set_connection_params(self.ip, self.local_tsap, self.remote_tsap)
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

    def disconnect(self) -> Tuple[bool, str]:
        with self._lock:
            was_connected = False
            if self.client is not None:
                try:
                    if self.client.get_connected():
                        was_connected = True
                        self.client.disconnect()
                except Exception:
                    pass
            self.is_connected = False
        self.status_changed.emit("Desconectado", False)
        return (True, "PLC desconectado exitosamente") if was_connected else (False, "PLC ya estaba desconectado")

    def write_vm_bool(self, byte: int, bit: int, value: bool) -> Tuple[bool, str]:
        """Escribe un bit en la memoria VM del Siemens LOGO! (DB 1) de forma thread-safe."""
        with self._lock:
            if not self.is_connected or not self.client:
                return False, "PLC no conectado"
            try:
                # db_number = 1 siempre para memoria VM en Siemens LOGO!
                data = self.client.db_read(1, int(byte), 1)
                set_bool(data, 0, int(bit), bool(value))
                self.client.db_write(1, int(byte), data)
                return True, f"VM {byte}.{bit} escrita exitosamente como {value}"
            except Exception as e:
                self.last_error = str(e)
                return False, f"Error escribiendo VM {byte}.{bit} como {value}: {e}"

    def read_vm_bool(self, byte: int, bit: int) -> Optional[bool]:
        """Lee un bit de la memoria VM del Siemens LOGO! (DB 1)."""
        with self._lock:
            if not self.is_connected or not self.client:
                return None
            try:
                data = self.client.db_read(1, int(byte), 1)
                return bool(get_bool(data, 0, int(bit)))
            except Exception as e:
                self.last_error = str(e)
                print(f"⚠️ [PLCClient] Error leyendo VM {byte}.{bit}: {e}")
                return None

    def read_vm_byte(self, byte: int = 0) -> Optional[int]:
        """Lee un byte completo de la memoria VM (DB 1) de forma atómica bajo lock."""
        with self._lock:
            if not self.is_connected or not self.client:
                return None
            try:
                data = self.client.db_read(1, int(byte), 1)
                return int(data[0])
            except Exception as e:
                self.last_error = str(e)
                print(f"⚠️ [PLCClient] Error leyendo byte VM {byte}: {e}")
                return None

    def send_result(self, approved: bool) -> bool:
        """Hook de resultado final.
        Nota: Byte 0 (VM0.0-VM0.3) está reservado para el ciclo de volteo de cama;
        no se sobreescribe aquí para evitar disparos/volteos accidentales.
        """
        return self.is_connected


class PLCWorker(QObject):
    """Hilo de monitoreo por flancos de subida (0 -> 1) sobre el Byte 0 (VM0.0 - VM0.3)."""

    senal_disparo = pyqtSignal(str)
    read_error = pyqtSignal(str)

    def __init__(self, interface: PLCClient, poll_interval: float = 0.1):
        super().__init__()
        self.plc = interface
        self.poll_interval = max(0.02, float(poll_interval))
        self.running = True
        self.byte_anterior = 0

    def run(self) -> None:
        self.running = True
        while self.running:
            if self.plc.is_connected:
                byte_actual = self.plc.read_vm_byte(0)
                if byte_actual is not None:
                    # Detectar qué bits pasaron de 0 a 1 (flanco de subida)
                    flancos = byte_actual & ~self.byte_anterior
                    if flancos > 0:
                        if flancos & 0x01:
                            self.senal_disparo.emit("VM0.0")
                        if flancos & 0x02:
                            self.senal_disparo.emit("VM0.1")
                        if flancos & 0x04:
                            self.senal_disparo.emit("VM0.2")
                        if flancos & 0x08:
                            self.senal_disparo.emit("VM0.3")
                    self.byte_anterior = byte_actual
                else:
                    self.read_error.emit(self.plc.last_error or "Error de lectura PLC")
            time.sleep(self.poll_interval)

    def stop(self) -> None:
        self.running = False


# Alias compatible con el código legado (plc_integration.py)
PLCInterface = PLCClient
