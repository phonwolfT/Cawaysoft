import os
import sys

# Configuración de variables de entorno para evitar colisiones de librerías y bytecode
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["CUDA_MODULE_LOADING"] = "LAZY"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

# Añadir el directorio raíz al path para importaciones limpias
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(BASE_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

# Importar torch antes de PyQt6 en Windows para evitar conflicto de inicialización de DLLs (WinError 1114 en c10.dll)
import torch  # noqa: F401
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont
from cawaysoft.ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)

    # Fuente estándar del sistema
    app.setFont(QFont("Segoe UI", 10))

    # Iniciar ventana principal modular (nueva interfaz en AppShell)
    window = MainWindow(base_dir=BASE_DIR)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
