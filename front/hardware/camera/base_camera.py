from typing import Dict, List, Optional, Tuple
from PyQt6.QtCore import QThread, pyqtSignal
import numpy as np


class BaseCamera(QThread):
    """Clase base abstracta para controladores de cámara."""

    frame_received = pyqtSignal(np.ndarray)
    status_changed = pyqtSignal(str, bool)  # (mensaje, conectado_bool)

    def __init__(self):
        super().__init__()
        self.is_connected = False
        self.is_streaming = False
        self.is_running = False
        self.capture_mode = "Por disparo"
        self.last_error = ""

    def list_devices(self) -> List[str]:
        raise NotImplementedError

    def open(self, device_index: int = 0) -> bool:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError

    def start_stream(self) -> None:
        raise NotImplementedError

    def stop_stream(self) -> None:
        raise NotImplementedError

    def set_capture_mode(self, mode: str) -> Tuple[bool, str]:
        self.capture_mode = mode
        return True, f"Modo de captura: {mode}"

    def get_parameters(self) -> Tuple[bool, Dict[str, float], str]:
        raise NotImplementedError

    def set_parameters(
        self,
        exposicion: float,
        ganancia: float,
        gamma: float,
        frame_rate: Optional[float] = None,
    ) -> Tuple[bool, str]:
        raise NotImplementedError

    def grab_frame(self, timeout_ms: int = 3000) -> Optional[np.ndarray]:
        raise NotImplementedError

    def trigger(self) -> None:
        frame = self.grab_frame()
        if frame is not None:
            self.frame_received.emit(frame)
