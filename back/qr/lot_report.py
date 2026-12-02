from datetime import datetime
from pathlib import Path
from typing import List, Optional, Union

from fpdf import FPDF

from ..db.models import GarmentRecord, LotSummary
from ..db.storage import DEFAULT_MEDIA_ROOT, _slugify
from .generator import QRService

AZUL = (32, 54, 96)
GRIS_CABECERA = (241, 245, 249)
GRIS_FILA = (250, 251, 252)
GRIS_TEXTO = (82, 95, 115)
GRIS_BORDE = (210, 216, 224)
NEGRO = (24, 32, 44)


def _clean(text: str) -> str:
    return str(text).replace("—", "-").replace("–", "-").replace("·", "-").strip()


class LotReportGenerator:
    """Genera el reporte PDF consolidado del lote:
    1. Resumen estadístico del lote (total, aceptadas, revisión, rechazadas, % aprobación).
    2. Tabla de trazabilidad para estampado: en cada fila aparece la prenda, sus datos y en la
       última columna la IMAGEN del código QR individual de esa prenda (que apunta a su PDF).
    """

    def __init__(self, media_root: Optional[Union[str, Path]] = None):
        self.media_root = Path(media_root).resolve() if media_root else DEFAULT_MEDIA_ROOT
        self.qr_service = QRService(self.media_root)

    def _draw_table_header(self, pdf: FPDF, col_w: tuple, headers: tuple) -> None:
        pdf.set_fill_color(*GRIS_CABECERA)
        pdf.set_text_color(*NEGRO)
        pdf.set_draw_color(*GRIS_BORDE)
        pdf.set_font("helvetica", "B", 8.5)
        for w, h in zip(col_w, headers):
            pdf.cell(w, 7.5, h, border="TB", align="C", fill=True)
        pdf.ln(7.5)

    def generate_lot_pdf(self, lot: LotSummary, garments: List[GarmentRecord]) -> str:
        folder = self.media_root / _slugify(lot.company_name) / _slugify(lot.codigo)
        folder.mkdir(parents=True, exist_ok=True)
        out_path = folder / f"Reporte_Consolidado_{_slugify(lot.codigo)}.pdf"

        pdf = FPDF(orientation="P", unit="mm", format="A4")
        pdf.set_margins(15, 15, 15)
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        # Encabezado institucional
        pdf.set_font("helvetica", "B", 13)
        pdf.set_text_color(*AZUL)
        pdf.cell(0, 7, "REPORTE CONSOLIDADO DE LOTE Y CODIGOS QR POR PRENDA", align="L", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("helvetica", "", 9)
        pdf.set_text_color(*GRIS_TEXTO)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        pdf.cell(0, 5, _clean(f"Empresa: {lot.company_name}   |   Lote: {lot.codigo}   |   Emitido: {now_str}"),
                 new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

        # Resumen estadístico del lote (limpio, sin QR gigante arriba)
        y_box = pdf.get_y()
        pdf.set_fill_color(*GRIS_CABECERA)
        pdf.set_draw_color(*GRIS_BORDE)
        pdf.rect(15, y_box, 180, 22, style="DF")

        pdf.set_xy(19, y_box + 3)
        pdf.set_font("helvetica", "B", 9.5)
        pdf.set_text_color(*NEGRO)
        pdf.cell(170, 5, "RESUMEN ESTADISTICO DEL LOTE")

        pdf.set_xy(19, y_box + 11)
        pdf.set_font("helvetica", "", 9)
        pdf.cell(36, 5, f"Total prendas: {lot.prendas}")
        pdf.cell(46, 5, f"Aceptadas (Aprobadas): {lot.aprobadas}")
        pdf.cell(34, 5, f"En revision: {lot.revision}")
        pdf.cell(32, 5, f"Rechazadas: {lot.rechazadas}")
        pdf.set_font("helvetica", "B", 9.5)
        pdf.set_text_color(*AZUL)
        pdf.cell(28, 5, f"Aprobacion: {lot.aprobacion_pct}%", align="R")

        pdf.set_y(y_box + 27)

        # Tabla: cada fila tiene el código de la prenda y en la última columna su imagen QR
        col_w = (26, 36, 36, 34, 22, 26)  # suma = 180 mm
        headers = ("Codigo Prenda", "Serial Estampado", "Fecha", "Genero / Talla", "Estado", "QR Prenda")
        self._draw_table_header(pdf, col_w, headers)

        row_h = 26.0  # alto suficiente para mostrar un QR nítido de 22x22 mm en cada fila
        qr_size = 21.5

        for idx, g in enumerate(garments):
            if pdf.get_y() + row_h > pdf.page_break_trigger:
                pdf.add_page()
                self._draw_table_header(pdf, col_w, headers)

            y_row = pdf.get_y()
            x_row = 15.0
            fill = idx % 2 == 1
            pdf.set_fill_color(*GRIS_FILA) if fill else pdf.set_fill_color(255, 255, 255)
            pdf.set_draw_color(*GRIS_BORDE)
            pdf.rect(x_row, y_row, 180.0, row_h, style="DF")

            qr_png, qr_url, serial = self.qr_service.ensure_garment_qr(
                lot.company_name, lot.codigo, g.codigo, g.pdf_path
            )

            # Textos centrados verticalmente en la fila
            y_text = y_row + (row_h - 5.5) / 2.0
            pdf.set_xy(x_row, y_text)
            pdf.set_text_color(*NEGRO)
            pdf.set_font("helvetica", "B", 9)
            pdf.cell(col_w[0], 5.5, _clean(g.codigo), align="C")

            pdf.set_font("helvetica", "B", 8.5)
            pdf.set_text_color(*AZUL)
            pdf.cell(col_w[1], 5.5, _clean(serial), align="C")

            pdf.set_font("helvetica", "", 8)
            pdf.set_text_color(*GRIS_TEXTO)
            pdf.cell(col_w[2], 5.5, _clean(g.fecha_display), align="C")

            pdf.set_text_color(*NEGRO)
            pdf.cell(col_w[3], 5.5, _clean(f"{g.genero} / {g.talla}"), align="C")

            pdf.set_font("helvetica", "B", 8.5)
            pdf.cell(col_w[4], 5.5, _clean(g.estado), align="C")

            # Columna derecha: Imagen QR individual de la prenda
            if Path(qr_png).exists():
                x_qr_col = x_row + sum(col_w[:5])
                x_qr = x_qr_col + (col_w[5] - qr_size) / 2.0
                y_qr = y_row + (row_h - qr_size) / 2.0
                pdf.image(qr_png, x=x_qr, y=y_qr, w=qr_size, h=qr_size)

            pdf.set_y(y_row + row_h)

        pdf.output(str(out_path))
        return str(out_path.resolve())
