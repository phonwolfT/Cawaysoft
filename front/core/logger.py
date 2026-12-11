import logging
import os
import sys
import threading
import traceback
from logging.handlers import RotatingFileHandler
from typing import Optional

_LOGGER_NAME = "cawaysoft"
_HOOKS_INSTALLED = False


def setup_logging(base_dir: str) -> logging.Logger:
    """Configura logging rotativo en archivo (5 MB x 3 respaldos) y consola."""
    logger = logging.getLogger(_LOGGER_NAME)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    log_dir = os.path.join(base_dir, "output", "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, "cawaysoft.log")

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(threadName)s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        log_path, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler(sys.stderr)
    stream_handler.setFormatter(fmt)
    stream_handler.setLevel(logging.WARNING)
    logger.addHandler(stream_handler)

    logger.info("Logger inicializado en %s", log_path)
    return logger


def get_logger(name: Optional[str] = None) -> logging.Logger:
    return logging.getLogger(f"{_LOGGER_NAME}.{name}" if name else _LOGGER_NAME)


def install_exception_hooks(logger: Optional[logging.Logger] = None) -> None:
    """Captura excepciones no controladas para registrar en log y evitar cierres bruscos en PyQt6."""
    global _HOOKS_INSTALLED
    if _HOOKS_INSTALLED:
        return
    _HOOKS_INSTALLED = True

    log = logger or get_logger()

    def _sys_excepthook(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        tb_text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        log.critical("Excepción no controlada en hilo principal:\n%s", tb_text)
        try:
            from PyQt6.QtWidgets import QApplication, QMessageBox

            app = QApplication.instance()
            if app is not None and threading.current_thread() is threading.main_thread():
                box = QMessageBox()
                box.setIcon(QMessageBox.Icon.Critical)
                box.setWindowTitle("Error inesperado - CawaySoft")
                box.setText(
                    "Ocurrió un error inesperado. La aplicación continuará activa y el detalle "
                    "se guardó en el archivo de registro."
                )
                box.setInformativeText(str(exc_value))
                box.setDetailedText(tb_text)
                box.exec()
        except Exception:
            pass

    def _thread_excepthook(args):
        tb_text = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        log.error("Excepción en hilo '%s':\n%s", getattr(args.thread, "name", "?"), tb_text)

    sys.excepthook = _sys_excepthook
    threading.excepthook = _thread_excepthook
