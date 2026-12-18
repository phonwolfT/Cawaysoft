import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from back.db.storage import resolve_media_path, to_relative_media_path
from front.core.config_store import HardwareConfigStore
from front.core.data_manager import DataManager
from front.core.vision.homography import HomographyManager
from front.core.vision.measurements import MeasurementEngine


class TestCoreVisionAndConfig(unittest.TestCase):
    def test_missing_keypoints_become_nan_and_none_measures(self):
        hm = HomographyManager()
        kpts = np.zeros((16, 2), dtype="float32")
        # Solo los puntos 8 y 9 (pecho) son válidos; el resto está ausente (0, 0)
        kpts[8] = [1500.0, 900.0]
        kpts[9] = [2500.0, 900.0]

        kpts_cm = hm.points_to_cm(kpts)
        self.assertTrue(np.isfinite(kpts_cm[8]).all())
        self.assertTrue(np.isfinite(kpts_cm[9]).all())
        self.assertTrue(np.isnan(kpts_cm[0]).all())
        self.assertTrue(np.isnan(kpts_cm[1]).all())

        metrics = MeasurementEngine.calculate_metrics(kpts_cm, is_flipped=False)
        self.assertIsNotNone(metrics["Contorno de Pecho"])
        self.assertGreater(metrics["Contorno de Pecho"], 0.0)
        self.assertIsNone(metrics["Ancho de Cuello"])
        self.assertIsNone(metrics["Largo manga izquierda"])

    def test_evaluate_inspection_handles_unmeasurable_and_status_rules(self):
        dim_csv = os.path.join(os.path.dirname(__file__), "..", "assets", "dimensions.csv")
        dm = DataManager(dimensions_csv=os.path.abspath(dim_csv))

        ref = dm.get_reference_values("Masculino", "M")
        self.assertIsNotNone(ref)

        # Todas exactas dentro de tolerancia -> APROBADO
        perfect = {
            "Contorno de Pecho": float(ref["ancho_pecho"]),
            "Ancho de Cuello": float(ref["ancho_cuello"]),
            "Largo manga izquierda": float(ref["largo_manga"]),
            "Largo manga derecha": float(ref["largo_manga"]),
            "Ancho manga izquierda": float(ref["sisa"]),
            "Ancho manga derecha": float(ref["sisa"]),
            "Ancho puño izquierdo": float(ref["punio"]),
            "Ancho puño derecho": float(ref["punio"]),
            "Conteo puntos corridos": 0,
            "Conteo huecos": 0,
        }
        res_ok = dm.evaluate_inspection(perfect, "Masculino", "M")
        self.assertEqual(res_ok["estado"], "APROBADO")

        # Una medida ausente (None) -> REVISIÓN con no_medible=True (no falla con TypeError ni 0 cm)
        partial = dict(perfect)
        partial["Ancho de Cuello"] = None
        res_nd = dm.evaluate_inspection(partial, "Masculino", "M")
        self.assertEqual(res_nd["estado"], "REVISIÓN")
        self.assertTrue(res_nd["dimensiones_no_medibles"])
        self.assertTrue(res_nd["detalles"]["Ancho de Cuello"]["no_medible"])
        self.assertIsNone(res_nd["detalles"]["Ancho de Cuello"]["valor"])

        # Una medida fuera de tolerancia -> RECHAZADO
        bad = dict(perfect)
        bad["Contorno de Pecho"] = float(ref["ancho_pecho"]) + 20.0
        res_fail = dm.evaluate_inspection(bad, "Masculino", "M")
        self.assertEqual(res_fail["estado"], "RECHAZADO")

    def test_hardware_config_store_round_trip(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = os.path.join(tmpdir, "hardware_config.json")
            store = HardwareConfigStore(cfg_path)
            defaults = store.load()
            self.assertEqual(defaults["camera_source"], "Simulación")

            store.save({"camera_source": "Hikrobot GigE/USB", "plc_ip": "192.168.1.50", "exposicion": 18000.0})
            reloaded = store.load()
            self.assertEqual(reloaded["camera_source"], "Hikrobot GigE/USB")
            self.assertEqual(reloaded["plc_ip"], "192.168.1.50")
            self.assertEqual(reloaded["exposicion"], 18000.0)
            self.assertEqual(reloaded["gamma"], 0.45)

    def test_relative_media_path_round_trip(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            sample = root / "Inka_saac" / "Lote_01" / "P_0001" / "Reporte.pdf"
            rel = to_relative_media_path(sample, root_dir=root)
            self.assertEqual(rel, "Inka_saac/Lote_01/P_0001/Reporte.pdf")
            resolved = resolve_media_path(rel, root_dir=root)
            self.assertEqual(Path(resolved), sample.resolve())

    def test_plc_vm_bool_read_write_and_worker_edge_detection(self):
        from front.hardware.plc.plc_client import PLCClient, PLCWorker

        class FakeSnap7Client:
            def __init__(self):
                self.vm = bytearray(4)

            def db_read(self, db_num, start, size):
                assert db_num == 1
                return bytearray(self.vm[start:start + size])

            def db_write(self, db_num, start, data):
                assert db_num == 1
                self.vm[start:start + len(data)] = data
                return 0

        plc = PLCClient()
        # Cuando está desconectado, write_vm_bool siempre devuelve tupla (False, msg)
        ok, msg = plc.write_vm_bool(0, 1, True)
        self.assertFalse(ok)
        self.assertIn("no conectado", msg.lower())

        # Con cliente conectado simulado: leer/escribir bits VM0.0..VM0.3
        fake = FakeSnap7Client()
        plc.client = fake
        plc.is_connected = True

        ok, _ = plc.write_vm_bool(0, 1, True)
        self.assertTrue(ok)
        self.assertTrue(plc.read_vm_bool(0, 1))
        self.assertFalse(plc.read_vm_bool(0, 0))

        # Probar detección por flancos 0 -> 1 en PLCWorker
        worker = PLCWorker(plc, poll_interval=0.02)
        emitted = []
        worker.senal_disparo.connect(emitted.append)

        # Estado inicial con VM0.1=1 -> debe emitir solo VM0.1 una vez (no repetir mientras siga en 1)
        fake.vm[0] = 0b00000010
        byte_actual = plc.read_vm_byte(0)
        flancos = byte_actual & ~worker.byte_anterior
        worker.byte_anterior = byte_actual
        self.assertEqual(flancos, 0x02)

        # Subir VM0.2 mientras VM0.1 sigue en 1 -> solo flanco en VM0.2 (0x04)
        fake.vm[0] = 0b00000110
        byte_actual = plc.read_vm_byte(0)
        flancos = byte_actual & ~worker.byte_anterior
        worker.byte_anterior = byte_actual
        self.assertEqual(flancos, 0x04)


if __name__ == "__main__":
    unittest.main()
