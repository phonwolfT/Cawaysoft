from datetime import datetime
from typing import Dict, List, Tuple

from .repository import QualityRepository

# (empresa, [(lote, pedido, ok, revision, rechazadas), ...])
_SEED_STRUCTURE: List[Tuple[str, List[Tuple[str, str, int, int, int]]]] = [
    (
        "Textiles Andinos S.A.",
        [
            ("Lote 01", "OC-2026-101", 1, 2, 3),
            ("Lote 03", "OC-2026-103", 1, 3, 2),
            ("Lote 06", "OC-2026-106", 3, 1, 2),
        ],
    ),
    (
        "Confecciones Inca",
        [
            ("Lote 01", "OC-2026-201", 0, 3, 3),
            ("Lote 02", "OC-2026-202", 1, 2, 3),
            ("Lote 05", "OC-2026-205", 1, 3, 2),
        ],
    ),
    (
        "Alpaca Export SAC",
        [
            ("Lote 01", "OC-2026-301", 0, 2, 4),
            ("Lote 02", "OC-2026-302", 1, 2, 3),
        ],
    ),
]

# Prendas exactas de Lote 06 (Textiles Andinos S.A.) para que coincidan con las capturas
_LOTE_06_EXACT = [
    ("P-0031", "27 nov 2026, 15:00", "Femenino",  "L",  1,  1,  "Aprobada"),
    ("P-0032", "27 nov 2026, 15:07", "Femenino",  "M",  8,  21, "Rechazada"),
    ("P-0033", "27 nov 2026, 15:14", "Masculino", "S",  3,  10, "Aprobada"),
    ("P-0034", "27 nov 2026, 15:21", "Femenino",  "XS", 10, 30, "Rechazada"),
    ("P-0035", "27 nov 2026, 15:28", "Femenino",  "XL", 5,  19, "Revisión"),
    ("P-0036", "27 nov 2026, 15:35", "Masculino", "L",  0,  8,  "Aprobada"),
]

_GENEROS = ("Masculino", "Femenino", "Femenino", "Masculino", "Femenino", "Femenino")
_TALLAS = ("L", "XL", "XS", "S", "M", "L")
_COLOR_MAP: Dict[str, str] = {
    "Aprobada": "#43A047",
    "Revisión": "#FFB300",
    "Rechazada": "#E53935",
}


def _demo_measures(approved: bool) -> Dict[str, Dict[str, object]]:
    delta = 0.2 if approved else 1.8
    return {
        "Contorno de Pecho": {"valor": round(52.0 + delta, 2), "referencia": 52.0, "tolerancia": 1.0, "diferencia": round(delta, 2), "aprobado": approved},
        "Ancho de Cuello": {"valor": 19.0, "referencia": 19.0, "tolerancia": 0.8, "diferencia": 0.0, "aprobado": True},
        "Largo manga izquierda": {"valor": round(60.0 - delta, 2), "referencia": 60.0, "tolerancia": 1.0, "diferencia": round(delta, 2), "aprobado": approved},
        "Largo manga derecha": {"valor": 60.1, "referencia": 60.0, "tolerancia": 1.0, "diferencia": 0.1, "aprobado": True},
        "Ancho manga izquierda": {"valor": 21.0, "referencia": 21.0, "tolerancia": 0.8, "diferencia": 0.0, "aprobado": True},
        "Ancho manga derecha": {"valor": 21.1, "referencia": 21.0, "tolerancia": 0.8, "diferencia": 0.1, "aprobado": True},
        "Ancho puño izquierdo": {"valor": 10.5, "referencia": 10.5, "tolerancia": 0.5, "diferencia": 0.0, "aprobado": True},
        "Ancho puño derecho": {"valor": 10.5, "referencia": 10.5, "tolerancia": 0.5, "diferencia": 0.0, "aprobado": True},
        "Largo de Cuerpo": {"valor": 66.0, "aprobado": True},
    }


def seed_if_empty(repo: QualityRepository) -> bool:
    """Puebla la base de datos SQLite solo si no existen empresas registradas."""
    if repo.list_companies():
        return False

    seq = 1
    base_dt = datetime(2026, 11, 27, 14, 0, 0)

    for company_name, lots in _SEED_STRUCTURE:
        repo.create_company(company_name)
        for lot_code, pedido, n_ok, n_rev, n_rech in lots:
            repo.ensure_lot(company_name, lot_code, pedido)

            if company_name == "Textiles Andinos S.A." and lot_code == "Lote 06":
                for code, disp, gen, sz, h, c, est in _LOTE_06_EXACT:
                    is_ok = est == "Aprobada"
                    repo.record_inspection(
                        company_name=company_name,
                        lot_code=lot_code,
                        pedido=pedido,
                        codigo_prenda=code,
                        genero=gen,
                        talla=sz,
                        huecos=h,
                        corridos=c,
                        estado=est,
                        color_estado=_COLOR_MAP[est],
                        dt=base_dt,
                        fecha_display_override=disp,
                        patrones=["Tejido jersey liso", "Rombos andinos - pecho"],
                        colores=[("Gris marengo", "#4B5563"), ("Naranja terracota", "#EA580C")],
                        detalles_medidas=_demo_measures(is_ok),
                    )
                    seq = max(seq, int(code.split("-")[1]) + 1)
                continue

            estados = (["Aprobada"] * n_ok) + (["Revisión"] * n_rev) + (["Rechazada"] * n_rech)
            for idx, est in enumerate(estados):
                while 31 <= seq <= 36:
                    seq += 1
                code = f"P-{seq:04d}"
                seq += 1
                h = 1 if est == "Aprobada" else (4 if est == "Revisión" else 9)
                c = 3 if est == "Aprobada" else (14 if est == "Revisión" else 24)
                disp = f"27 nov 2026, 14:{(idx * 7) % 60:02d}"
                is_ok = est == "Aprobada"
                repo.record_inspection(
                    company_name=company_name,
                    lot_code=lot_code,
                    pedido=pedido,
                    codigo_prenda=code,
                    genero=_GENEROS[idx % len(_GENEROS)],
                    talla=_TALLAS[idx % len(_TALLAS)],
                    huecos=h,
                    corridos=c,
                    estado=est,
                    color_estado=_COLOR_MAP[est],
                    dt=base_dt,
                    fecha_display_override=disp,
                    patrones=["Tejido punto liso"],
                    colores=[("Gris andino", "#6B7280")],
                    detalles_medidas=_demo_measures(is_ok),
                )

    return True
