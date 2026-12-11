import tempfile
import unittest
from pathlib import Path

import numpy as np

from back.db.connection import DatabaseConnection
from back.db.repository import QualityRepository
from back.db.seed import seed_if_empty
from back.db.storage import MediaStorage
from back.qr.generator import QRService


class TestQualityRepository(unittest.TestCase):
    def setUp(self):
        self.db = DatabaseConnection(":memory:")
        self.repo = QualityRepository(self.db)
        seed_if_empty(self.repo)

    def tearDown(self):
        self.db.close()

    def test_seed_companies_aggregates(self):
        companies = self.repo.list_companies()
        self.assertEqual(len(companies), 3)

        by_name = {c.nombre: c for c in companies}
        ta = by_name["Textiles Andinos S.A."]
        self.assertEqual(ta.lotes, 3)
        self.assertEqual(ta.prendas, 18)
        self.assertEqual(ta.aprobadas, 5)
        self.assertEqual(ta.revision, 6)
        self.assertEqual(ta.rechazadas, 7)
        self.assertEqual(ta.aprobacion_pct, 28)

        ci = by_name["Confecciones Inca"]
        self.assertEqual(ci.as_tuple(), ("Confecciones Inca", 3, 18, 11, 8))

        ae = by_name["Alpaca Export SAC"]
        self.assertEqual(ae.as_tuple(), ("Alpaca Export SAC", 2, 12, 8, 7))

    def test_list_lots_for_company(self):
        lots = self.repo.list_lots("Textiles Andinos S.A.")
        self.assertEqual([l.codigo for l in lots], ["Lote 06", "Lote 03", "Lote 01"])
        self.assertEqual(lots[0].as_tuple(), ("Lote 06", "OC-2026-106", 6, 3, 1, 2))

    def test_query_garments_filtering_and_pagination(self):
        all_p = self.repo.query_garments("Textiles Andinos S.A.", "Lote 06", page=0, page_size=6)
        self.assertEqual(all_p.total, 6)
        self.assertEqual(all_p.items[0].codigo, "P-0036")
        self.assertEqual(all_p.items[-1].codigo, "P-0031")

        # Filtro por estado
        ok_only = self.repo.query_garments("Textiles Andinos S.A.", "Lote 06", estado="Aprobada")
        self.assertEqual(ok_only.total, 3)
        self.assertTrue(all(g.estado == "Aprobada" for g in ok_only.items))

        # Filtro por búsqueda parcial de ID
        search_res = self.repo.query_garments("Textiles Andinos S.A.", "Lote 06", search="0034")
        self.assertEqual(search_res.total, 1)
        self.assertEqual(search_res.items[0].codigo, "P-0034")
        self.assertEqual(search_res.items[0].estado, "Rechazada")

        # Paginación de 2 en 2
        p1 = self.repo.query_garments("Textiles Andinos S.A.", "Lote 06", page=1, page_size=2)
        self.assertEqual(p1.total, 6)
        self.assertEqual(p1.total_pages, 3)
        self.assertEqual([g.codigo for g in p1.items], ["P-0034", "P-0033"])

    def test_record_inspection_and_media_storage(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = MediaStorage(tmpdir)
            dummy_img = np.zeros((120, 160, 3), dtype=np.uint8)
            paths = storage.save_garment_bundle(
                empresa="Textiles Andinos S.A.",
                lote="Lote 06",
                codigo_prenda="P-0099",
                frontal_orig=dummy_img,
                frontal_defects=dummy_img,
                frontal_measures=dummy_img,
            )
            self.assertTrue(Path(paths["img_frontal_defects"]).exists())

            qr_service = QRService(tmpdir)
            qr_png, qr_url, qr_serial = qr_service.ensure_garment_qr(
                "Textiles Andinos S.A.", "Lote 06", "P-0099", paths["pdf_target"]
            )
            qr_bytes = Path(qr_png).read_bytes()

            rec = self.repo.record_inspection(
                company_name="Textiles Andinos S.A.",
                lot_code="Lote 06",
                codigo_prenda="P-0099",
                genero="Masculino",
                talla="M",
                huecos=0,
                corridos=0,
                estado="APROBADO",
                media_paths=paths,
                pdf_path=paths["pdf_target"],
                qr_serial=qr_serial,
                qr_url=qr_url,
                qr_path=qr_png,
                qr_image=qr_bytes,
                detalles_medidas={
                    "Contorno de Pecho": {"valor": 52.1, "referencia": 52.0, "tolerancia": 1.0, "diferencia": 0.1, "aprobado": True}
                },
            )
            self.assertEqual(rec.estado, "Aprobada")
            self.assertEqual(len(rec.medidas), 1)
            self.assertEqual(rec.medidas[0].parametro, "Contorno de Pecho")
            self.assertEqual(rec.qr_serial, qr_serial)
            self.assertEqual(rec.qr_url, qr_url)
            self.assertEqual(rec.qr_path, qr_png)
            self.assertIsNotNone(rec.qr_image)
            self.assertTrue(rec.qr_image.startswith(b"\x89PNG"))

            # Verificar que los listados paginados NO cargan el BLOB qr_image en memoria
            page = self.repo.query_garments("Textiles Andinos S.A.", "Lote 06", search="P-0099")
            self.assertEqual(page.total, 1)
            self.assertIsNone(page.items[0].qr_image)
            self.assertEqual(page.items[0].qr_serial, qr_serial)

            # Y el detalle individual SÍ devuelve el BLOB PNG
            detail = self.repo.get_garment_detail("P-0099")
            self.assertIsNotNone(detail.qr_image)
            self.assertTrue(detail.qr_image.startswith(b"\x89PNG"))

            lot_summary = self.repo.get_lot_summary("Textiles Andinos S.A.", "Lote 06")
            self.assertEqual(lot_summary.prendas, 7)
            self.assertEqual(lot_summary.aprobadas, 4)

    def test_crud_company_cascade_delete(self):
        self.repo.rename_company("Alpaca Export SAC", "Alpaca Export Perú")
        renamed = self.repo.get_company_summary("Alpaca Export Perú")
        self.assertIsNotNone(renamed)
        self.assertEqual(renamed.prendas, 12)

        deleted = self.repo.delete_company("Alpaca Export Perú")
        self.assertTrue(deleted)
        self.assertIsNone(self.repo.get_company_summary("Alpaca Export Perú"))


if __name__ == "__main__":
    unittest.main()
