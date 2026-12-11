"""
Generador profesional de Reportes PDF de Control de Calidad de Prendas (fpdf2).
Estructura de logos opcionales en la misma carpeta:
    logos/miPrudi.png   (PRODUCE)
    logos/itp.png       (ITP red CITE)
    logos/cite.png      (CITE textil camélidos Cusco)

Contenido del reporte:
  1. Encabezado institucional + Metadatos de inspección (Fecha, Género, Talla, Estado Global).
  2. Sección 1 - Inspección de Defectos: imágenes procesadas Frontal y Posterior + conteo de Huecos y Puntos corridos.
  3. Sección 2 - Metrología y Medidas: imágenes procesadas Frontal y Posterior con cotas + tabla comparativa completa.
  4. Sección 3 - Patrones y Colores: colores detectados y patrones (por defecto Nulo / Nulo, o Color sólido / Sin patrones).
"""
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from fpdf import FPDF
from PIL import Image, ImageChops

BASE = Path(__file__).parent
LOGOS = BASE / "logos"
DEFAULT_REPORTS_DIR = Path(__file__).resolve().parents[2] / "output" / "reports"

# Paleta sobria y técnica (estilo certificado de laboratorio / ISO)
AZUL = (32, 54, 96)             # Azul marino institucional
GRIS_CABECERA = (241, 245, 249) # Fondo gris neutro para cabeceras de tabla/sección
GRIS_FILA = (250, 251, 252)     # Cebra muy sutil en filas
GRIS_TEXTO = (82, 95, 115)      # Texto secundario
GRIS_BORDE = (210, 216, 224)    # Líneas divisorias finas
NEGRO = (24, 32, 44)            # Texto principal

_MESES_ES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
_LOGO_CACHE: Dict[str, Tuple[str, int, int]] = {}


def _format_date_es(dt: datetime) -> str:
    return f"{dt.day:02d} {_MESES_ES[dt.month - 1]} {dt.year}, {dt.strftime('%H:%M')}"


def _clean_text(text: str) -> str:
    """Asegura compatibilidad con fuentes estándar Latin-1 de FPDF."""
    return (
        str(text)
        .replace("✅", "")
        .replace("❌", "")
        .replace("—", "-")
        .replace("–", "-")
        .replace("×", "x")
        .strip()
    )


def _get_trimmed_logo(path: Path) -> Tuple[str, int, int]:
    """Recorta márgenes transparentes o blancos alrededor del logo para que se vea a su tamaño real."""
    key = f"{path.resolve()}:{path.stat().st_mtime_ns}"
    if key in _LOGO_CACHE and os.path.exists(_LOGO_CACHE[key][0]):
        return _LOGO_CACHE[key]

    im = Image.open(path).convert("RGBA")
    # 1. Recortar por canal alfa (transparencia)
    alpha = im.split()[3]
    bbox = alpha.point(lambda p: 255 if p > 12 else 0).getbbox()
    if bbox:
        im = im.crop(bbox)

    # 2. Aplanar sobre blanco y recortar márgenes blancos sobrantes
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    flat = Image.alpha_composite(bg, im).convert("RGB")
    diff = ImageChops.difference(flat, Image.new("RGB", flat.size, (255, 255, 255)))
    bbox2 = diff.convert("L").point(lambda p: 255 if p > 12 else 0).getbbox()
    if bbox2:
        im = im.crop(bbox2)

    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    tmp.close()
    im.save(tmp.name, "PNG")
    _LOGO_CACHE[key] = (tmp.name, im.width, im.height)
    return _LOGO_CACHE[key]


class Formato(FPDF):
    ALTO_BANDA_HEADER = 13.0  # mm
    # Alturas individuales (mm) tras recortar márgenes vacíos:
    # PRODUCE (izq), ITP (centro), CITE textil camélidos Cusco (der)
    ALTOS_LOGOS = (11.0, 12.0, 10.5)

    def header(self):
        logos = [LOGOS / "miPrudi.png", LOGOS / "itp.png", LOGOS / "cite.png"]
        existentes = [p for p in logos if p.exists()]

        y_top = 8.0
        if len(existentes) == 3:
            recortados = [_get_trimmed_logo(p) for p in logos]
            anchos = []
            for (_, w, h), h_mm in zip(recortados, self.ALTOS_LOGOS):
                anchos.append(h_mm * w / h)

            x_izq = self.l_margin
            x_cen = (self.w - anchos[1]) / 2.0
            x_der = self.w - self.r_margin - anchos[2]
            for (tmp_path, _, _), x, h_mm in zip(recortados, (x_izq, x_cen, x_der), self.ALTOS_LOGOS):
                y_pos = y_top + (self.ALTO_BANDA_HEADER - h_mm) / 2.0
                self.image(tmp_path, x=x, y=y_pos, h=h_mm)
            y_linea = y_top + self.ALTO_BANDA_HEADER + 2.5
        else:
            self.set_y(y_top)
            self.set_font("helvetica", "B", 8)
            self.set_text_color(*GRIS_TEXTO)
            self.cell(60, 6, "PRODUCE", align="L")
            self.cell(60, 6, "ITP red CITE", align="C")
            self.cell(0, 6, "CITE Textil Camelidos Cusco", align="R")
            self.ln(6)
            y_linea = self.get_y() + 1

        self.set_draw_color(*AZUL)
        self.set_line_width(0.45)
        self.line(self.l_margin, y_linea, self.w - self.r_margin, y_linea)
        self.set_line_width(0.2)
        self.set_y(y_linea + 4)

    def footer(self):
        self.set_y(-13)
        self.set_font("helvetica", "I", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 8, "Reporte de control de calidad de prendas - CawaySoft", align="L")
        self.set_x(self.l_margin)
        self.cell(0, 8, f"Pagina {self.page_no()} de {{nb}}", align="R")


class QualityReportGenerator:
    """Genera y administra los archivos PDF de reportes de inspección."""

    def __init__(self, reports_dir: Optional[Path | str] = None):
        self.reports_dir = Path(reports_dir) if reports_dir else DEFAULT_REPORTS_DIR
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def _next_report_path(self) -> Path:
        existing = sorted(self.reports_dir.glob("Reporte_prenda_*.pdf"))
        next_num = len(existing) + 1
        while True:
            candidate = self.reports_dir / f"Reporte_prenda_{next_num:04d}.pdf"
            if not candidate.exists():
                return candidate
            next_num += 1

    def list_reports(self) -> List[Dict[str, str]]:
        """Devuelve la lista de PDFs generados (más recientes primero) para ReportsPage."""
        if not self.reports_dir.exists():
            return []
        files = sorted(self.reports_dir.glob("*.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)
        items = []
        for f in files:
            dt = datetime.fromtimestamp(f.stat().st_mtime)
            items.append({
                "name": f.name,
                "date": _format_date_es(dt),
                "path": str(f.resolve()),
            })
        return items

    @staticmethod
    def _save_temp_jpg(img_bgr: Optional[np.ndarray]) -> Optional[str]:
        if img_bgr is None:
            return None
        tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
        tmp.close()
        cv2.imwrite(tmp.name, img_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return tmp.name

    @staticmethod
    def _section_title(pdf: Formato, num: str, title: str) -> None:
        """Encabezado de sección sobrio: barra lateral azul marino + fondo gris neutro."""
        y = pdf.get_y()
        usable_w = pdf.w - pdf.l_margin - pdf.r_margin
        pdf.set_fill_color(*GRIS_CABECERA)
        pdf.set_draw_color(*GRIS_BORDE)
        pdf.rect(pdf.l_margin, y, usable_w, 6.5, style="DF")
        # Acento izquierdo institucional
        pdf.set_fill_color(*AZUL)
        pdf.rect(pdf.l_margin, y, 1.8, 6.5, style="F")

        pdf.set_xy(pdf.l_margin + 4, y + 0.8)
        pdf.set_text_color(*AZUL)
        pdf.set_font("helvetica", "B", 9.5)
        pdf.cell(usable_w - 6, 5, f"{num}. {_clean_text(title)}")
        pdf.set_y(y + 8.5)

    @classmethod
    def _place_two_images_stacked(
        cls,
        pdf: Formato,
        img_top: Optional[np.ndarray],
        img_bottom: Optional[np.ndarray],
        label_top: str = "Vista frontal",
        label_bottom: str = "Vista posterior",
        box_h: float = 88.0,
    ) -> None:
        """Coloca dos imágenes apiladas verticalmente a todo el ancho útil (180 mm) para máxima legibilidad."""
        usable_w = pdf.w - pdf.l_margin - pdf.r_margin  # 180 mm en A4 con margen 15
        x_box = pdf.l_margin
        temps = []
        try:
            for label, img in ((label_top, img_top), (label_bottom, img_bottom)):
                if pdf.get_y() + box_h + 9.0 > pdf.page_break_trigger:
                    pdf.add_page()

                y_top = pdf.get_y()
                pdf.set_font("helvetica", "B", 9)
                pdf.set_text_color(*NEGRO)
                pdf.set_xy(x_box, y_top)
                pdf.cell(usable_w, 5, _clean_text(label), align="L")

                y_img = y_top + 5.2
                pdf.set_draw_color(*GRIS_BORDE)
                pdf.set_fill_color(250, 250, 250)
                pdf.rect(x_box, y_img, usable_w, box_h, style="DF")

                tmp_path = cls._save_temp_jpg(img)
                if tmp_path:
                    temps.append(tmp_path)
                    ih, iw = img.shape[:2]
                    scale = min((usable_w - 2.0) / iw, (box_h - 2.0) / ih)
                    draw_w = iw * scale
                    draw_h = ih * scale
                    dx = x_box + (usable_w - draw_w) / 2.0
                    dy = y_img + (box_h - draw_h) / 2.0
                    pdf.image(tmp_path, x=dx, y=dy, w=draw_w, h=draw_h)
                else:
                    pdf.set_xy(x_box, y_img + box_h / 2 - 3)
                    pdf.set_font("helvetica", "I", 8.5)
                    pdf.set_text_color(*GRIS_TEXTO)
                    pdf.cell(usable_w, 6, "Sin imagen", align="C")

                pdf.set_y(y_img + box_h + 3.0)
        finally:
            for t in temps:
                try:
                    os.remove(t)
                except OSError:
                    pass

    def generate(
        self,
        data: Dict[str, Any],
        gender: str = "N/A",
        size: str = "N/A",
        patterns: Optional[List[str]] = None,
        colors: Optional[List[Tuple[str, str]]] = None,
        output_path: Optional[Path | str] = None,
    ) -> Dict[str, str]:
        """
        Genera el PDF completo de la prenda analizada y devuelve un dict:
            {"name": nombre_pdf, "date": fecha_formateada, "path": ruta_absoluta}
        """
        out_file = Path(output_path) if output_path else self._next_report_path()
        out_file.parent.mkdir(parents=True, exist_ok=True)

        now = datetime.now()
        res = data.get("result", {})
        estado_raw = str(res.get("estado", "EN ESPERA")).upper()
        huecos = int(data.get("huecos", 0))
        corridos = int(data.get("corridos", 0))
        detalles: Dict[str, Any] = res.get("detalles", {}) or {}
        mf: Dict[str, Any] = data.get("metrics_front", {}) or {}
        mp: Dict[str, Any] = data.get("metrics_back", {}) or {}

        pdf = Formato(orientation="P", unit="mm", format="A4")
        pdf.alias_nb_pages()
        pdf.set_margins(15, 15, 15)
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        # Título principal
        pdf.set_font("helvetica", "B", 13)
        pdf.set_text_color(*AZUL)
        pdf.cell(0, 6.5, "REPORTE DE CONTROL DE CALIDAD DE PRENDAS", align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1.5)

        # Banda de metadatos generales
        pdf.set_fill_color(*GRIS_CABECERA)
        pdf.set_draw_color(*GRIS_BORDE)
        y_meta = pdf.get_y()
        pdf.rect(pdf.l_margin, y_meta, 180, 11.5, style="DF")

        pdf.set_xy(pdf.l_margin + 3, y_meta + 1.8)
        pdf.set_font("helvetica", "B", 7.5)
        pdf.set_text_color(*GRIS_TEXTO)
        pdf.cell(42, 3.8, "CODIGO DE REPORTE")
        pdf.cell(45, 3.8, "FECHA Y HORA")
        pdf.cell(50, 3.8, "ESPECIFICACION")
        pdf.cell(40, 3.8, "DICTAMEN FINAL")

        pdf.set_xy(pdf.l_margin + 3, y_meta + 5.8)
        pdf.set_font("helvetica", "B", 8.8)
        pdf.set_text_color(*NEGRO)
        pdf.cell(42, 4.5, _clean_text(out_file.stem))
        pdf.set_font("helvetica", "", 8.8)
        pdf.cell(45, 4.5, now.strftime("%Y-%m-%d %H:%M:%S"))
        pdf.cell(50, 4.5, _clean_text(f"Genero: {gender}  |  Talla: {size}"))
        pdf.set_font("helvetica", "B", 8.8)
        pdf.cell(40, 4.5, _clean_text(estado_raw))
        pdf.set_y(y_meta + 14)

        # =========================================================================
        # 1. INSPECCIÓN DE DEFECTOS (Frontal arriba + Posterior abajo + Conteo)
        # =========================================================================
        self._section_title(pdf, "1", "INSPECCION DE DEFECTOS SUPERFICIALES")
        self._place_two_images_stacked(
            pdf,
            data.get("defects_front"),
            data.get("defects_back"),
            label_top="Vista frontal (defectos)",
            label_bottom="Vista posterior (defectos)",
            box_h=92.0,
        )

        # Resumen de conteo de defectos
        y_def = pdf.get_y()
        pdf.set_fill_color(*GRIS_FILA)
        pdf.set_draw_color(*GRIS_BORDE)
        pdf.rect(pdf.l_margin, y_def, 180, 9, style="DF")
        pdf.set_xy(pdf.l_margin + 4, y_def + 2.0)
        pdf.set_font("helvetica", "B", 8.8)
        pdf.set_text_color(*NEGRO)
        pdf.cell(60, 5, f"Cantidad de Huecos: {huecos}")
        pdf.cell(65, 5, f"Cantidad de Puntos Corridos: {corridos}")
        pdf.set_text_color(*GRIS_TEXTO)
        pdf.set_font("helvetica", "", 8.5)
        pdf.cell(50, 5, f"Total defectos detectados: {huecos + corridos}", align="R")

        # =========================================================================
        # 2. METROLOGÍA Y MEDIDAS (Página 2: Frontal arriba + Posterior abajo + Tabla)
        # =========================================================================
        pdf.add_page()
        self._section_title(pdf, "2", "CONTROL DIMENSIONAL Y MEDIDAS (CM)")
        self._place_two_images_stacked(
            pdf,
            data.get("measures_front"),
            data.get("measures_back"),
            label_top=f"Vista frontal (cotas) - Talla {size}",
            label_bottom=f"Vista posterior (cotas) - Talla {size}",
            box_h=72.0,
        )

        # Tabla de medidas sobria y limpia (estilo informe técnico)
        col_widths = (56, 24, 24, 24, 28, 24)  # Total = 180 mm
        headers = ("Parametro", "Frontal", "Posterior", "Promedio", "Referencia", "Estado")

        y_th = pdf.get_y()
        pdf.set_fill_color(*GRIS_CABECERA)
        pdf.set_text_color(*NEGRO)
        pdf.set_draw_color(*GRIS_BORDE)
        pdf.set_font("helvetica", "B", 8)
        for w_col, h_text in zip(col_widths, headers):
            align = "L" if h_text == "Parametro" else "C"
            pdf.cell(w_col, 6, f"  {h_text}" if align == "L" else h_text, border="TB", align=align, fill=True)
        pdf.ln(6)
        # Línea inferior más marcada bajo la cabecera de tabla
        pdf.set_draw_color(*AZUL)
        pdf.set_line_width(0.35)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
        pdf.set_line_width(0.2)
        pdf.set_draw_color(*GRIS_BORDE)

        for idx, (param_name, info) in enumerate(detalles.items()):
            fill_row = (idx % 2 == 1)
            pdf.set_fill_color(*GRIS_FILA) if fill_row else pdf.set_fill_color(255, 255, 255)

            val_f = mf.get(param_name, info.get("valor")) if mf else info.get("valor")
            val_p = mp.get(param_name, info.get("valor")) if mp else info.get("valor")
            val_avg = info.get("valor")

            def _fmt_pdf_cm(v):
                return f"{float(v):.2f} cm" if v is not None else "N/D"

            unmeasurable = bool(info.get("no_medible")) or val_avg is None
            has_ref = ("referencia" in info and info["referencia"] is not None)
            if unmeasurable:
                ref_str = (
                    f"{info['referencia']:.1f} +/- {info.get('tolerancia', 0.0):.1f} cm"
                    if has_ref else "-"
                )
                passed = False
                status_str = "No medible"
            elif has_ref:
                ref_str = f"{info['referencia']:.1f} +/- {info.get('tolerancia', 0.0):.1f} cm"
                passed = bool(info.get("aprobado", True))
                status_str = "Conforme" if passed else "Fuera de tol."
            else:
                ref_str = "-"
                passed = True
                status_str = "-"

            pdf.set_text_color(*NEGRO)
            pdf.set_font("helvetica", "", 8)
            pdf.cell(col_widths[0], 5.0, f"  {_clean_text(param_name)}", border="B", align="L", fill=fill_row)
            pdf.cell(col_widths[1], 5.0, _fmt_pdf_cm(val_f), border="B", align="C", fill=fill_row)
            pdf.cell(col_widths[2], 5.0, _fmt_pdf_cm(val_p), border="B", align="C", fill=fill_row)

            pdf.set_font("helvetica", "B", 8)
            pdf.cell(col_widths[3], 5.0, _fmt_pdf_cm(val_avg), border="B", align="C", fill=fill_row)
            pdf.set_font("helvetica", "", 8)
            pdf.set_text_color(*GRIS_TEXTO)
            pdf.cell(col_widths[4], 5.0, ref_str, border="B", align="C", fill=fill_row)

            if not has_ref:
                pdf.set_font("helvetica", "", 8)
                pdf.set_text_color(*GRIS_TEXTO)
            elif passed:
                pdf.set_font("helvetica", "", 8)
                pdf.set_text_color(*NEGRO)
            else:
                pdf.set_font("helvetica", "B", 8)
                pdf.set_text_color(*NEGRO)
            pdf.cell(col_widths[5], 5.0, status_str, border="B", align="C", fill=fill_row)
            pdf.ln(5.0)

        pdf.ln(2.5)

        # =========================================================================
        # 3. PATRONES Y COLORES (Por el momento: Nulo / Nulo si no se proporcionan)
        # =========================================================================
        if pdf.get_y() + 22 > pdf.page_break_trigger:
            pdf.add_page()

        self._section_title(pdf, "3", "ANALISIS DE PATRONES Y COLORES")

        patrones_str = ", ".join(_clean_text(p) for p in patterns) if patterns else "Nulo (Sin patrones)"
        if colors:
            colores_str = ", ".join(f"{_clean_text(n)} ({hx})" for n, hx in colors)
        else:
            colores_str = "Nulo (Color solido)"

        y_pc = pdf.get_y()
        pdf.set_fill_color(*GRIS_FILA)
        pdf.set_draw_color(*GRIS_BORDE)
        pdf.rect(pdf.l_margin, y_pc, 180, 11, style="DF")

        pdf.set_xy(pdf.l_margin + 4, y_pc + 1.6)
        pdf.set_font("helvetica", "B", 8.2)
        pdf.set_text_color(*NEGRO)
        pdf.cell(42, 4, "Patrones detectados:")
        pdf.set_font("helvetica", "", 8.2)
        pdf.set_text_color(*GRIS_TEXTO)
        pdf.cell(130, 4, patrones_str)

        pdf.set_xy(pdf.l_margin + 4, y_pc + 5.8)
        pdf.set_font("helvetica", "B", 8.2)
        pdf.set_text_color(*NEGRO)
        pdf.cell(42, 4, "Colores detectados:")
        pdf.set_font("helvetica", "", 8.2)
        pdf.set_text_color(*GRIS_TEXTO)
        pdf.cell(130, 4, colores_str)

        pdf.output(str(out_file))
        print(f"📄 [PDF] Reporte generado: {out_file}")
        return {
            "name": out_file.name,
            "date": _format_date_es(now),
            "path": str(out_file.resolve()),
        }


def generate_quality_report(
    data: Dict[str, Any],
    gender: str = "N/A",
    size: str = "N/A",
    patterns: Optional[List[str]] = None,
    colors: Optional[List[Tuple[str, str]]] = None,
    output_path: Optional[Path | str] = None,
) -> Dict[str, str]:
    """Atajo directo para generar un reporte PDF de inspección."""
    return QualityReportGenerator().generate(
        data=data,
        gender=gender,
        size=size,
        patterns=patterns,
        colors=colors,
        output_path=output_path,
    )


if __name__ == "__main__":
    gen = QualityReportGenerator()
    info = gen.generate(data={}, gender="Masculino", size="M", output_path=BASE / "formato_control_calidad.pdf")
    print("PDF generado:", info["path"])
