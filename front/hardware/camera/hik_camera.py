import sys
import os
import time
import numpy as np
import cv2
from ctypes import *
from .base_camera import BaseCamera

# Asegurar importación de MvImport
sys.path.append(os.path.abspath("MvImport"))
try:
    from MvImport.MvCameraControl_class import *
    HIK_AVAILABLE = True
except Exception as e:
    HIK_AVAILABLE = False
    print(f"⚠️ [HikCamera] MvImport no disponible: {e}")

class HikCamera(BaseCamera):
    """Controlador para cámaras industriales Hikrobot GigE / USB."""

    def __init__(self, device_index: int = 0):
        super().__init__()
        self.device_index = device_index
        self.cam_obj = None
        self.device_list = MV_CC_DEVICE_INFO_LIST() if HIK_AVAILABLE else None

    @staticmethod
    def enumerate_devices() -> int:
        if not HIK_AVAILABLE:
            return 0
        dev_list = MV_CC_DEVICE_INFO_LIST()
        ret = MvCamera.MV_CC_EnumDevices(MV_GIGE_DEVICE | MV_USB_DEVICE, dev_list)
        if ret == 0:
            return int(dev_list.nDeviceNum)
        return 0

    def open(self) -> bool:
        if not HIK_AVAILABLE:
            self.status_changed.emit("Driver Hikrobot no disponible", False)
            return False

        num = self.enumerate_devices()
        if num == 0:
            self.status_changed.emit("Ninguna cámara Hikrobot encontrada", False)
            return False

        try:
            self.cam_obj = MvCamera()
            st_dev = cast(self.device_list.pDeviceInfo[self.device_index], POINTER(MV_CC_DEVICE_INFO)).contents
            ret = self.cam_obj.MV_CC_CreateHandle(st_dev)
            if ret != 0:
                self.status_changed.emit(f"Error creando handle: {ret}", False)
                return False

            ret = self.cam_obj.MV_CC_OpenDevice(MV_ACCESS_Exclusive, 0)
            if ret != 0:
                self.status_changed.emit(f"Error abriendo cámara: {ret}", False)
                return False

            self.is_connected = True
            self.status_changed.emit("Cámara Hikrobot Conectada", True)
            return True
        except Exception as e:
            self.status_changed.emit(f"Fallo conexión: {e}", False)
            return False

    def close(self):
        self.stop_stream()
        if self.cam_obj and self.is_connected:
            try:
                self.cam_obj.MV_CC_CloseDevice()
                self.cam_obj.MV_CC_DestroyHandle()
            except Exception:
                pass
        self.is_connected = False
        self.status_changed.emit("Cámara Desconectada", False)

    def start_stream(self):
        if self.is_connected and not self.is_streaming:
            self.cam_obj.MV_CC_StartGrabbing()
            self.is_streaming = True
            self.is_running = True
            self.start()

    def stop_stream(self):
        if self.is_connected and self.is_streaming:
            self.is_streaming = False
            self.is_running = False
            self.wait(500)
            if self.cam_obj:
                try:
                    self.cam_obj.MV_CC_StopGrabbing()
                except Exception:
                    pass

    def run(self):
        st_frame = MV_FRAME_OUT()
        while self.is_running:
            ret = self.cam_obj.MV_CC_GetImageBuffer(st_frame, 1000)
            if ret == 0:
                p_data = st_frame.pBufAddr
                info = st_frame.stFrameInfo
                # Convertir a imagen OpenCV / NumPy según PixelType
                # Se libera el buffer de inmediato
                self.cam_obj.MV_CC_FreeImageBuffer(st_frame)
            time.sleep(0.01)
