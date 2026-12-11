import os
import sys
import time
from ctypes import POINTER, byref, c_bool, c_ubyte, cast, memset, sizeof, string_at
from threading import Lock
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from .base_camera import BaseCamera


def _add_mvimport_paths() -> None:
    """Agrega posibles rutas del SDK Hikrobot MVS (MvImport) a sys.path."""
    here = os.path.dirname(os.path.abspath(__file__))
    front_dir = os.path.abspath(os.path.join(here, "..", ".."))
    repo_root = os.path.abspath(os.path.join(front_dir, ".."))

    candidates = [
        os.path.abspath("MvImport"),
        os.path.join(front_dir, "MvImport"),
        os.path.join(repo_root, "MvImport"),
        r"C:\Program Files (x86)\MVS\Development\Samples\Python\MvImport",
        r"C:\Program Files\MVS\Development\Samples\Python\MvImport",
    ]
    runenv = os.environ.get("MVCAM_COMMON_RUNENV", "")
    if runenv:
        candidates.append(os.path.join(runenv, "..", "..", "Development", "Samples", "Python", "MvImport"))

    for path in candidates:
        norm = os.path.abspath(path)
        if os.path.isdir(norm):
            parent = os.path.dirname(norm)
            for p in (norm, parent):
                if p not in sys.path:
                    sys.path.insert(0, p)


_add_mvimport_paths()

HIK_IMPORT_ERROR = ""
try:
    try:
        from MvImport.MvCameraControl_class import *  # noqa: F401, F403
    except ImportError:
        from MvCameraControl_class import *  # noqa: F401, F403
    HIK_AVAILABLE = True
except Exception as e:
    HIK_AVAILABLE = False
    HIK_IMPORT_ERROR = str(e)
    print(f"⚠️ [HikCamera] MvImport no disponible: {e}")

# Constantes de respaldo en caso de variantes del SDK MVS
_PIXEL_MONO8 = 0x01080001
_PIXEL_RGB8_PACKED = 0x02180014
_PIXEL_BGR8_PACKED = 0x02180015

# Valores por defecto al conectar la cámara (iluminación óptima)
DEFAULT_FRAME_RATE = 25.6
DEFAULT_EXPOSURE_TIME = 16667.0   # µs (~16.67 ms)
DEFAULT_GAIN = 3.0                # dB
DEFAULT_GAMMA = 0.45              # < 1.0 aclara la imagen


def _decode_c_str(buf) -> str:
    """Decodifica arreglos ctypes de bytes/c_ubyte terminados en nulo."""
    try:
        raw = bytes(buf)
        return raw.split(b"\x00", 1)[0].decode("utf-8", errors="ignore").strip()
    except Exception:
        return ""


class HikCamera(BaseCamera):
    """Controlador para cámaras industriales Hikrobot GigE / USB mediante MVS SDK (MvImport)."""

    def __init__(self, device_index: int = 0):
        super().__init__()
        self.device_index = device_index
        self.cam_obj = None
        self.device_list = MV_CC_DEVICE_INFO_LIST() if HIK_AVAILABLE else None
        self.device_names: List[str] = []
        self.is_grabbing = False
        self.frame_rate = DEFAULT_FRAME_RATE
        self.exposure_time = DEFAULT_EXPOSURE_TIME
        self.gain = DEFAULT_GAIN
        self.gamma = DEFAULT_GAMMA
        self._grab_lock = Lock()
        self._frame_lock = Lock()
        self._latest_frame: Optional[np.ndarray] = None

    @staticmethod
    def is_sdk_available() -> bool:
        return HIK_AVAILABLE

    @staticmethod
    def _format_device_name(idx: int, st_dev) -> str:
        gige_flag = globals().get("MV_GIGE_DEVICE", 1)
        usb_flag = globals().get("MV_USB_DEVICE", 4)
        if st_dev.nTLayerType == gige_flag:
            info = st_dev.SpecialInfo.stGigEInfo
            model = _decode_c_str(info.chModelName) or "Hikrobot GigE"
            user_name = _decode_c_str(info.chUserDefinedName)
            ip_int = int(info.nCurrentIp)
            ip_str = (
                f"{(ip_int >> 24) & 0xFF}.{(ip_int >> 16) & 0xFF}."
                f"{(ip_int >> 8) & 0xFF}.{ip_int & 0xFF}"
            )
            label = f"{model} ({user_name})" if user_name else model
            return f"[{idx}] GigE · {label} - {ip_str}"
        if st_dev.nTLayerType == usb_flag:
            info = st_dev.SpecialInfo.stUsb3VInfo
            model = _decode_c_str(info.chModelName) or "Hikrobot USB"
            serial = _decode_c_str(info.chSerialNumber)
            suffix = f" - SN:{serial}" if serial else ""
            return f"[{idx}] USB · {model}{suffix}"
        return f"[{idx}] Cámara Hikrobot"

    def list_devices(self) -> List[str]:
        """Enumera cámaras GigE/USB conectadas, almacena self.device_list y retorna sus nombres."""
        self.device_names = []
        if not HIK_AVAILABLE:
            self.last_error = "SDK Hikrobot (MvImport) no disponible"
            return []

        dev_list = MV_CC_DEVICE_INFO_LIST()
        tlayer = globals().get("MV_GIGE_DEVICE", 1) | globals().get("MV_USB_DEVICE", 4)
        ret = MvCamera.MV_CC_EnumDevices(tlayer, dev_list)
        if ret != 0:
            self.last_error = f"Error enumerando cámaras (0x{ret & 0xFFFFFFFF:X})"
            return []

        self.device_list = dev_list
        count = int(dev_list.nDeviceNum)
        for i in range(count):
            st_dev = cast(dev_list.pDeviceInfo[i], POINTER(MV_CC_DEVICE_INFO)).contents
            self.device_names.append(self._format_device_name(i, st_dev))

        self.last_error = "" if count > 0 else "Ninguna cámara Hikrobot encontrada"
        return list(self.device_names)

    @staticmethod
    def enumerate_devices() -> int:
        if not HIK_AVAILABLE:
            return 0
        dev_list = MV_CC_DEVICE_INFO_LIST()
        tlayer = globals().get("MV_GIGE_DEVICE", 1) | globals().get("MV_USB_DEVICE", 4)
        ret = MvCamera.MV_CC_EnumDevices(tlayer, dev_list)
        if ret == 0:
            return int(dev_list.nDeviceNum)
        return 0

    def open(self, device_index: Optional[int] = None) -> bool:
        if not HIK_AVAILABLE:
            self.last_error = "SDK Hikrobot (MvImport) no disponible"
            self.status_changed.emit(self.last_error, False)
            return False

        if self.is_connected:
            self.close()

        if device_index is not None:
            self.device_index = int(device_index)

        if self.device_list is None or int(self.device_list.nDeviceNum) == 0:
            self.list_devices()

        num = int(self.device_list.nDeviceNum) if self.device_list is not None else 0
        if num == 0:
            self.last_error = "Ninguna cámara Hikrobot encontrada"
            self.status_changed.emit(self.last_error, False)
            return False

        if self.device_index < 0 or self.device_index >= num:
            self.device_index = 0

        try:
            self.cam_obj = MvCamera()
            st_dev = cast(
                self.device_list.pDeviceInfo[self.device_index],
                POINTER(MV_CC_DEVICE_INFO),
            ).contents

            ret = self.cam_obj.MV_CC_CreateHandle(st_dev)
            if ret != 0:
                self.last_error = f"Error creando handle (0x{ret & 0xFFFFFFFF:X})"
                self.status_changed.emit(self.last_error, False)
                self.cam_obj = None
                return False

            access_mode = globals().get("MV_ACCESS_Exclusive", 1)
            ret = self.cam_obj.MV_CC_OpenDevice(access_mode, 0)
            if ret != 0:
                self.cam_obj.MV_CC_DestroyHandle()
                self.cam_obj = None
                self.last_error = f"Error abriendo cámara (0x{ret & 0xFFFFFFFF:X})"
                self.status_changed.emit(self.last_error, False)
                return False

            # Para cámaras GigE, configurar el tamaño óptimo de paquete para evitar pérdida de frames
            if st_dev.nTLayerType == globals().get("MV_GIGE_DEVICE", 1):
                try:
                    pkt_size = self.cam_obj.MV_CC_GetOptimalPacketSize()
                    if int(pkt_size) > 0:
                        self.cam_obj.MV_CC_SetIntValue("GevSCPSPacketSize", int(pkt_size))
                except Exception:
                    pass

            self.is_connected = True
            self.last_error = ""

            # Secuencia exacta al conectar:
            # 1) Configurar modo de disparo (sin iniciar grabbing aún)
            self._configure_trigger_mode(self.capture_mode)
            # 2) Aplicar parámetros de iluminación inmediatamente al conectar (antes de iniciar stream)
            self.set_parameters(
                self.exposure_time,
                self.gain,
                self.gamma,
                frame_rate=self.frame_rate,
            )
            # 3) Iniciar adquisición / hilo de captura
            with self._grab_lock:
                self._ensure_grabbing()
            if self.capture_mode.lower().startswith("continua"):
                self.start_stream()

            name = (
                self.device_names[self.device_index]
                if self.device_index < len(self.device_names)
                else f"Cámara #{self.device_index}"
            )
            self.status_changed.emit(f"Conectada ({name})", True)
            return True
        except Exception as e:
            self.last_error = f"Fallo conexión: {e}"
            self.status_changed.emit(self.last_error, False)
            self._safe_cleanup_handle()
            return False

    def _safe_cleanup_handle(self) -> None:
        if self.cam_obj is not None:
            try:
                if self.is_grabbing:
                    self.cam_obj.MV_CC_StopGrabbing()
            except Exception:
                pass
            try:
                self.cam_obj.MV_CC_CloseDevice()
            except Exception:
                pass
            try:
                self.cam_obj.MV_CC_DestroyHandle()
            except Exception:
                pass
        self.cam_obj = None
        self.is_grabbing = False
        self.is_connected = False

    def close(self) -> None:
        self.stop_stream()
        with self._grab_lock:
            self._safe_cleanup_handle()
        with self._frame_lock:
            self._latest_frame = None
        self.status_changed.emit("Desconectada", False)

    def _ensure_grabbing(self) -> bool:
        if not self.is_connected or self.cam_obj is None:
            return False
        if not self.is_grabbing:
            ret = self.cam_obj.MV_CC_StartGrabbing()
            if ret != 0:
                self.last_error = f"Error iniciando adquisición (0x{ret & 0xFFFFFFFF:X})"
                return False
            self.is_grabbing = True
        return True

    def start_stream(self) -> None:
        if self.is_connected and not self.is_streaming:
            with self._grab_lock:
                if not self._ensure_grabbing():
                    return
            self.is_streaming = True
            self.is_running = True
            self.start()

    def stop_stream(self) -> None:
        if self.is_streaming or self.is_running:
            self.is_streaming = False
            self.is_running = False
            self.wait(1500)

    def _configure_trigger_mode(self, mode: str) -> Tuple[bool, str]:
        """Configura TriggerMode / TriggerSource en la cámara sin iniciar aún el grabbing."""
        trig_off = globals().get("MV_TRIGGER_MODE_OFF", 0)
        trig_on = globals().get("MV_TRIGGER_MODE_ON", 1)
        trig_sw = globals().get("MV_TRIGGER_SOURCE_SOFTWARE", 7)

        with self._grab_lock:
            try:
                if self.is_grabbing:
                    self.cam_obj.MV_CC_StopGrabbing()
                    self.is_grabbing = False

                if mode.lower().startswith("continua"):
                    ret = self.cam_obj.MV_CC_SetEnumValue("TriggerMode", trig_off)
                    if ret != 0:
                        self.last_error = f"No se pudo activar modo continuo (0x{ret & 0xFFFFFFFF:X})"
                        return False, self.last_error
                else:
                    ret = self.cam_obj.MV_CC_SetEnumValue("TriggerMode", trig_on)
                    if ret != 0:
                        self.last_error = f"No se pudo activar modo disparo (0x{ret & 0xFFFFFFFF:X})"
                        return False, self.last_error
                    ret_src = self.cam_obj.MV_CC_SetEnumValue("TriggerSource", trig_sw)
                    if ret_src != 0:
                        self.last_error = f"No se pudo fijar disparo por software (0x{ret_src & 0xFFFFFFFF:X})"
                        return False, self.last_error
            except Exception as e:
                self.last_error = f"Error cambiando modo de captura: {e}"
                return False, self.last_error

        self.last_error = ""
        return True, f"Captura configurada: {mode}"

    def set_capture_mode(self, mode: str) -> Tuple[bool, str]:
        """Configura modo 'Continua' (TriggerMode=Off) o 'Por disparo' (TriggerMode=On, Software)."""
        self.capture_mode = mode
        if not self.is_connected or self.cam_obj is None:
            return True, f"Modo pendiente: {mode}"

        # Detener hilo de streaming continuo antes de cambiar parámetros de disparo
        self.stop_stream()

        ok, msg = self._configure_trigger_mode(mode)
        if not ok:
            return False, msg

        with self._grab_lock:
            if not self._ensure_grabbing():
                return False, self.last_error

        if mode.lower().startswith("continua"):
            self.start_stream()

        self.last_error = ""
        return True, f"Captura configurada: {mode}"

    def get_parameters(self) -> Tuple[bool, Dict[str, float], str]:
        """Lee Exposición (µs), Ganancia (dB) y Gamma desde la cámara conectada."""
        if not self.is_connected or self.cam_obj is None:
            msg = "Cámara Hikrobot no conectada"
            self.last_error = msg
            return False, {}, msg

        params: Dict[str, float] = {}
        errors: List[str] = []

        def _read_float(node_name: str, key: str, digits: int):
            st_val = MVCC_FLOATVALUE()
            memset(byref(st_val), 0, sizeof(MVCC_FLOATVALUE))
            ret = self.cam_obj.MV_CC_GetFloatValue(node_name, st_val)
            if ret == 0:
                params[key] = round(float(st_val.fCurValue), digits)
            else:
                errors.append(f"{node_name} (0x{ret & 0xFFFFFFFF:X})")

        with self._grab_lock:
            _read_float("ExposureTime", "exposicion", 1)
            _read_float("Gain", "ganancia", 2)
            _read_float("Gamma", "gamma", 2)

        if not params:
            msg = "No se pudieron leer parámetros: " + ", ".join(errors)
            self.last_error = msg
            return False, {}, msg

        if errors:
            msg = f"Parámetros leídos (omitidos: {', '.join(errors)})"
        else:
            msg = "Parámetros leídos desde cámara"
        self.last_error = ""
        return True, params, msg

    def set_parameters(
        self,
        exposicion: float = DEFAULT_EXPOSURE_TIME,
        ganancia: float = DEFAULT_GAIN,
        gamma: float = DEFAULT_GAMMA,
        frame_rate: Optional[float] = None,
    ) -> Tuple[bool, str]:
        """Escribe Exposición (µs), Ganancia (dB), Gamma (modo User) y FPS en la cámara conectada."""
        fps = float(self.frame_rate if frame_rate is None else frame_rate)
        self.exposure_time = float(exposicion)
        self.gain = float(ganancia)
        self.gamma = float(gamma)
        self.frame_rate = fps

        if not self.is_connected or self.cam_obj is None:
            msg = "Cámara Hikrobot no conectada"
            self.last_error = msg
            return False, msg

        errors: List[str] = []
        with self._grab_lock:
            # 1. Desactivar modos automáticos y activar Gamma en modo "User" (clave para evitar imagen oscura)
            try:
                self.cam_obj.MV_CC_SetEnumValue("ExposureAuto", 0)
            except Exception:
                pass
            try:
                self.cam_obj.MV_CC_SetEnumValue("GainAuto", 0)
            except Exception:
                pass
            try:
                self.cam_obj.MV_CC_SetBoolValue("GammaEnable", c_bool(True))
                self.cam_obj.MV_CC_SetStringValue("GammaSelector", "User")
            except Exception:
                pass

            # 2. Aplicar Exposición, Ganancia, Gamma y FPS
            ret_exp = self.cam_obj.MV_CC_SetFloatValue("ExposureTime", self.exposure_time)
            if ret_exp != 0:
                errors.append(f"Exposición (0x{ret_exp & 0xFFFFFFFF:X})")

            ret_gain = self.cam_obj.MV_CC_SetFloatValue("Gain", self.gain)
            if ret_gain != 0:
                errors.append(f"Ganancia (0x{ret_gain & 0xFFFFFFFF:X})")

            ret_gamma = self.cam_obj.MV_CC_SetFloatValue("Gamma", self.gamma)
            if ret_gamma != 0:
                errors.append(f"Gamma (0x{ret_gamma & 0xFFFFFFFF:X})")

            try:
                self.cam_obj.MV_CC_SetBoolValue("AcquisitionFrameRateEnable", c_bool(True))
            except Exception:
                pass
            try:
                self.cam_obj.MV_CC_SetFloatValue("AcquisitionFrameRate", self.frame_rate)
            except Exception:
                pass

        if errors:
            msg = "Error aplicando: " + ", ".join(errors)
            self.last_error = msg
            return False, msg

        self.last_error = ""
        return True, "Parámetros aplicados en cámara"

    @staticmethod
    def color_numpy(data, width: int, height: int) -> np.ndarray:
        """Reconstruye una imagen RGB (H, W, 3) desde un buffer RGB8_Packed."""
        n = int(width * height * 3)
        data_ = np.frombuffer(data, count=n, dtype=np.uint8, offset=0)
        num_array = np.zeros((height, width, 3), dtype=np.uint8)
        num_array[:, :, 0] = data_[0:n:3].reshape(height, width)
        num_array[:, :, 1] = data_[1:n:3].reshape(height, width)
        num_array[:, :, 2] = data_[2:n:3].reshape(height, width)
        return num_array

    def _convert_frame_to_bgr(self, st_frame) -> Optional[np.ndarray]:
        """Convierte un MV_FRAME_OUT de Hikrobot a imagen OpenCV BGR (uint8)."""
        info = st_frame.stFrameInfo
        width = int(info.nWidth)
        height = int(info.nHeight)
        pixel_type = int(info.enPixelType)
        frame_len = int(info.nFrameLen)

        if width <= 0 or height <= 0 or not st_frame.pBufAddr:
            return None

        bgr_type = globals().get("PixelType_Gvsp_BGR8_Packed", _PIXEL_BGR8_PACKED)
        rgb_type = globals().get("PixelType_Gvsp_RGB8_Packed", _PIXEL_RGB8_PACKED)
        mono_type = globals().get("PixelType_Gvsp_Mono8", _PIXEL_MONO8)

        # Rutas rápidas si la cámara entrega RGB8_Packed, BGR8_Packed o Mono8 directo
        if pixel_type == rgb_type and frame_len >= width * height * 3:
            raw = string_at(st_frame.pBufAddr, width * height * 3)
            rgb = self.color_numpy(raw, width, height)
            return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

        if pixel_type == bgr_type and frame_len >= width * height * 3:
            raw = string_at(st_frame.pBufAddr, width * height * 3)
            return np.frombuffer(raw, dtype=np.uint8).reshape((height, width, 3)).copy()

        if pixel_type == mono_type and frame_len >= width * height:
            raw = string_at(st_frame.pBufAddr, width * height)
            gray = np.frombuffer(raw, dtype=np.uint8).reshape((height, width))
            return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

        # Conversión universal usando MVS SDK a RGB8_Packed -> BGR para OpenCV
        if "MV_CC_PIXEL_CONVERT_PARAM" in globals():
            dst_size = width * height * 3
            dst_buf = (c_ubyte * dst_size)()
            st_convert = MV_CC_PIXEL_CONVERT_PARAM()
            memset(byref(st_convert), 0, sizeof(MV_CC_PIXEL_CONVERT_PARAM))
            st_convert.nWidth = width
            st_convert.nHeight = height
            st_convert.pSrcData = cast(st_frame.pBufAddr, POINTER(c_ubyte))
            st_convert.nSrcDataLen = frame_len
            st_convert.enSrcPixelType = pixel_type
            st_convert.enDstPixelType = rgb_type
            st_convert.pDstBuffer = dst_buf
            st_convert.nDstBufferSize = dst_size

            ret = self.cam_obj.MV_CC_ConvertPixelType(st_convert)
            if ret == 0:
                rgb = self.color_numpy(dst_buf, width, height)
                return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

        return None

    def grab_frame(self, timeout_ms: int = 3000) -> Optional[np.ndarray]:
        """Captura un fotograma BGR. En modo 'Por disparo' emite TriggerSoftware."""
        if not self.is_connected or self.cam_obj is None:
            self.last_error = "Cámara Hikrobot no conectada"
            return None

        # Si el hilo de captura continua está corriendo y ya tiene un frame, devolver copia inmediata
        if self.capture_mode.lower().startswith("continua") and self.is_streaming:
            deadline = time.monotonic() + (timeout_ms / 1000.0)
            while time.monotonic() < deadline:
                with self._frame_lock:
                    if self._latest_frame is not None:
                        return self._latest_frame.copy()
                time.sleep(0.02)
            self.last_error = "Tiempo de espera agotado recibiendo imagen en modo continuo"
            return None

        # Captura directa (modo 'Por disparo' o sin hilo continuo activo)
        with self._grab_lock:
            if not self._ensure_grabbing():
                return None

            if not self.capture_mode.lower().startswith("continua"):
                # Vaciar posibles fotogramas rezagados en buffer tras un timeout previo
                st_stale = MV_FRAME_OUT()
                for _ in range(4):
                    memset(byref(st_stale), 0, sizeof(MV_FRAME_OUT))
                    if self.cam_obj.MV_CC_GetImageBuffer(st_stale, 0) == 0:
                        self.cam_obj.MV_CC_FreeImageBuffer(st_stale)
                    else:
                        break

                ret_trig = self.cam_obj.MV_CC_SetCommandValue("TriggerSoftware")
                if ret_trig != 0:
                    self.last_error = f"Error enviando disparo software (0x{ret_trig & 0xFFFFFFFF:X})"
                    return None

            st_frame = MV_FRAME_OUT()
            memset(byref(st_frame), 0, sizeof(MV_FRAME_OUT))
            ret = self.cam_obj.MV_CC_GetImageBuffer(st_frame, int(timeout_ms))
            if ret != 0:
                self.last_error = f"No se recibió imagen de cámara (0x{ret & 0xFFFFFFFF:X})"
                return None

            try:
                frame = self._convert_frame_to_bgr(st_frame)
            finally:
                self.cam_obj.MV_CC_FreeImageBuffer(st_frame)

        if frame is None:
            self.last_error = "No se pudo convertir el formato de píxel de la cámara"
            return None

        self.last_error = ""
        with self._frame_lock:
            self._latest_frame = frame
        self.frame_received.emit(frame)
        return frame.copy()

    def run(self):
        st_frame = MV_FRAME_OUT()
        while self.is_running:
            frame = None
            with self._grab_lock:
                if not self.is_connected or self.cam_obj is None or not self.is_grabbing:
                    break
                memset(byref(st_frame), 0, sizeof(MV_FRAME_OUT))
                ret = self.cam_obj.MV_CC_GetImageBuffer(st_frame, 500)
                if ret == 0:
                    try:
                        frame = self._convert_frame_to_bgr(st_frame)
                    finally:
                        self.cam_obj.MV_CC_FreeImageBuffer(st_frame)

            if frame is not None:
                with self._frame_lock:
                    self._latest_frame = frame
                self.frame_received.emit(frame)
            else:
                time.sleep(0.01)
