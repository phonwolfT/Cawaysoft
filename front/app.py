import os
import sys

# Configuración de variables de entorno para evitar colisiones de librerías y bytecode
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["CUDA_MODULE_LOADING"] = "LAZY"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

# Añadir front/ y la raíz del repositorio (donde viven front/ y back/) al sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))          # .../cawaysoft/front
WORKSPACE_ROOT = os.path.dirname(BASE_DIR)                     # .../cawaysoft
for p in (BASE_DIR, WORKSPACE_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)


def _load_env_file(env_path: str) -> None:
    if not os.path.exists(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v


_load_env_file(os.path.join(BASE_DIR, ".env"))

# Importar torch antes de PyQt6 en Windows para evitar conflicto de inicialización de DLLs (WinError 1114 en c10.dll)
import torch  # noqa: F401
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont

try:
    from front.core.logger import install_exception_hooks, setup_logging
    from front.ui.main_window import MainWindow
except ImportError:
    from core.logger import install_exception_hooks, setup_logging
    from ui.main_window import MainWindow


def main():
    logger = setup_logging(BASE_DIR)
    install_exception_hooks(logger)

    app = QApplication(sys.argv)

    # Fuente estándar del sistema
    app.setFont(QFont("Segoe UI", 10))

    # Iniciar ventana principal modular conectada a SQLite (back/db)
    window = MainWindow(base_dir=BASE_DIR)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
