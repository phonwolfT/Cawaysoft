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

    def open(self) -> bool:
        raise NotImplementedError

    def close(self):
        raise NotImplementedError

    def start_stream(self):
        raise NotImplementedError

    def stop_stream(self):
        raise NotImplementedError

    def trigger(self):
        pass
