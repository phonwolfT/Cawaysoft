from dataclasses import dataclass, field
from typing import Dict, Generic, List, Optional, Tuple, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class PageResult(Generic[T]):
    """Resultado paginado genérico para tablas con filtros rápidos."""
    items: List[T]
    total: int
    page: int
    page_size: int

    @property
    def total_pages(self) -> int:
        return max(1, -(-self.total // self.page_size)) if self.page_size > 0 else 1


@dataclass(frozen=True)
class CompanySummary:
    """Resumen agregado de una empresa / unidad productiva."""
    id: int
    nombre: str
    lotes: int
    prendas: int
    aprobadas: int
    revision: int
    rechazadas: int

    @property
    def aprobacion_pct(self) -> int:
        return round(100 * self.aprobadas / self.prendas) if self.prendas > 0 else 0

    def as_tuple(self) -> Tuple[str, int, int, int, int]:
        """Formato compatible con ClientCard: (nombre, lotes, prendas, aprobacion_pct, rechazadas)."""
        return (self.nombre, self.lotes, self.prendas, self.aprobacion_pct, self.rechazadas)


@dataclass(frozen=True)
class LotSummary:
    """Resumen agregado de un lote dentro de una empresa."""
    id: int
    company_id: int
    company_name: str
    codigo: str
    pedido: str
    prendas: int
    aprobadas: int
    revision: int
    rechazadas: int

    @property
    def aprobacion_pct(self) -> int:
        return round(100 * self.aprobadas / self.prendas) if self.prendas > 0 else 0

    def as_tuple(self) -> Tuple[str, str, int, int, int, int]:
        """Formato compatible con CompanyPage: (lote, pedido, prendas, ok, revision, rechazadas)."""
        return (self.codigo, self.pedido, self.prendas, self.aprobadas, self.revision, self.rechazadas)


@dataclass(frozen=True)
class MeasureRecord:
    """Medida dimensional de una prenda analizada."""
    parametro: str
    frontal: float
    posterior: float
    promedio: float
    referencia: Optional[float]
    tolerancia: Optional[float]
    diferencia: Optional[float]
    aprobado: bool


@dataclass(frozen=True)
class GarmentRecord:
    """Registro completo de una prenda inspeccionada, incluyendo rutas a imágenes y PDF."""
    id: int
    codigo: str
    lot_id: int
    lote: str
    company_id: int
    empresa: str
    pedido: str
    genero: str
    talla: str
    huecos: int
    corridos: int
    estado: str
    color_estado: str
    fecha_iso: str
    fecha_display: str
    img_frontal_orig: str = ""
    img_posterior_orig: str = ""
    img_frontal_defects: str = ""
    img_posterior_defects: str = ""
    img_frontal_measures: str = ""
    img_posterior_measures: str = ""
    pdf_path: str = ""
    qr_serial: str = ""
    qr_url: str = ""
    qr_path: str = ""
    qr_image: Optional[bytes] = None
    patrones: List[str] = field(default_factory=list)
    colores: List[Tuple[str, str]] = field(default_factory=list)
    medidas: List[MeasureRecord] = field(default_factory=list)

    def as_dict(self) -> Dict[str, object]:
        """Diccionario compatible con LotPage y GarmentPage."""
        return {
            "db_id": self.id,
            "id": self.codigo,
            "fecha": self.fecha_display,
            "fecha_iso": self.fecha_iso,
            "empresa": self.empresa,
            "lote": self.lote,
            "pedido": self.pedido,
            "genero": self.genero,
            "talla": self.talla,
            "huecos": self.huecos,
            "corridos": self.corridos,
            "estado": self.estado,
            "color_estado": self.color_estado,
            "img_frontal_orig": self.img_frontal_orig,
            "img_posterior_orig": self.img_posterior_orig,
            "img_frontal_defects": self.img_frontal_defects,
            "img_posterior_defects": self.img_posterior_defects,
            "img_frontal_measures": self.img_frontal_measures,
            "img_posterior_measures": self.img_posterior_measures,
            "pdf_path": self.pdf_path,
            "qr_serial": self.qr_serial,
            "qr_url": self.qr_url,
            "qr_path": self.qr_path,
            "qr_image": self.qr_image,
            "patrones": list(self.patrones),
            "colores": list(self.colores),
        }
