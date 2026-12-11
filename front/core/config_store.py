import json
import os
from typing import Any, Dict

DEFAULT_HARDWARE_CONFIG: Dict[str, Any] = {
    "camera_source": "Simulación",
    "capture_mode": "Por disparo",
    "exposicion": 16667.0,
    "ganancia": 3.0,
    "gamma": 0.45,
    "plc_ip": "192.168.0.3",
    "plc_rack": 0,
    "plc_slot": 1,
}


class HardwareConfigStore:
    """Persiste la configuración de cámara y PLC en JSON para conservarla entre reinicios."""

    def __init__(self, config_path: str):
        self.config_path = config_path

    def load(self) -> Dict[str, Any]:
        cfg = dict(DEFAULT_HARDWARE_CONFIG)
        if not os.path.exists(self.config_path):
            return cfg
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for key, default_val in DEFAULT_HARDWARE_CONFIG.items():
                    if key in data and data[key] is not None:
                        cfg[key] = data[key]
        except Exception:
            return dict(DEFAULT_HARDWARE_CONFIG)
        return cfg

    def save(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        cfg = self.load()
        for key in DEFAULT_HARDWARE_CONFIG:
            if key in updates and updates[key] is not None:
                cfg[key] = updates[key]
        os.makedirs(os.path.dirname(os.path.abspath(self.config_path)), exist_ok=True)
        tmp_path = f"{self.config_path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, self.config_path)
        return cfg
