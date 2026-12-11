from PyQt6.QtWidgets import QWidget, QHBoxLayout, QStackedWidget
from PyQt6.QtCore import Qt

from .components.sidebar import Sidebar, icon_path
from .components.modern_scroll_area import ModernScrollArea
from .pages.companies_page import CompaniesPage
from .pages.company_page import CompanyPage
from .pages.lot_page import LotPage
from .pages.garment_page import GarmentPage
from .pages.inspection_page import InspectionPage
from .pages.defects_page import DefectsPage
from .pages.measures_page import MeasuresPage
from .pages.patterns_page import PatternsPage
from .pages.reports_page import ReportsPage
from .pages.settings_page import SettingsPage

# Menú lateral: (clave, texto, icono)
MENU_ITEMS = [
    ("companies", "Unidades productivas", icon_path("home")),
    ("company", "Empresa", icon_path("grid")),
    ("inspection", "Inspección", icon_path("camera")),
]


class AppShell(QWidget):
    """Flujo: Unidades productivas → Empresa → Lote → Prenda (Defectos / Medidas /
    Patrones y colores / Reporte PDF). Inspección y Configuración están en el menú.
    """

    def __init__(self, repository=None, parent=None):
        super().__init__(parent)
        self._repo = repository
        self.current_empresa = "Textiles Andinos S.A."
        self.current_lote = "Lote 06"
        self.current_oc = ""

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("AppShell")
        self.setStyleSheet("QWidget#AppShell { background-color: #F3F3F3; }")

        self.companies = CompaniesPage(repository=repository)
        self.company = CompanyPage(repository=repository)
        self.lot = LotPage(repository=repository)
        self.inspection = InspectionPage()
        self.defects = DefectsPage()
        self.measures = MeasuresPage()
        self.patterns = PatternsPage()
        self.reports = ReportsPage()
        self.settings = SettingsPage()
        # Las 4 métricas viven como pestañas dentro de la prenda
        self.garment = GarmentPage(self.defects, self.measures, self.patterns, self.reports, repository=repository)

        # clave -> pantalla (la de Unidades productivas va sola, sin menú)
        self.pages = {
            "company": self.company,
            "lot": self.lot,
            "garment": self.garment,
            "inspection": self.inspection,
            "settings": self.settings,
        }

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Nivel 0: Unidades productivas (sola, sin menú) | Nivel 1: menú + pantallas
        self.root_stack = QStackedWidget()
        outer.addWidget(self.root_stack)
        self.root_stack.addWidget(self.companies)

        workspace = QWidget()
        root = QHBoxLayout(workspace)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.root_stack.addWidget(workspace)

        self.sidebar = Sidebar(items=MENU_ITEMS)
        self.sidebar.button("inspection").setVisible(False)  # aparece al elegir un lote
        root.addWidget(self.sidebar)

        # Cada pantalla va dentro de su propio scroll (la barra queda al borde derecho)
        self.stack = QStackedWidget()
        self._index = {}
        for key, page in self.pages.items():
            self._index[key] = self.stack.addWidget(ModernScrollArea(page))
        root.addWidget(self.stack, 1)

        # Navegación
        self.sidebar.item_selected.connect(self.show_page)
        self.companies.session_started.connect(self._on_session_started)
        self.companies.company_selected.connect(self.open_company)

        self.company.back_requested.connect(lambda: self.show_page("companies"))
        self.company.lote_selected.connect(self.open_lote)
        self.company.session_started.connect(self._on_session_started)

        self.lot.companies_requested.connect(lambda: self.show_page("companies"))
        self.lot.company_requested.connect(self.open_company)
        self.lot.new_inspection_requested.connect(self._start_new_inspection)
        self.lot.garment_selected.connect(self.open_garment)

        self.inspection.view_garment_requested.connect(
            lambda g: self.open_garment(g, return_to="inspection")
        )
        self.garment.back_requested.connect(lambda: self.show_page(self._garment_return_page))

        self._garment_return_page = "lot"
        self._in_lote = False
        self.show_page("companies")

    def set_repository(self, repo) -> None:
        self._repo = repo
        self.companies.set_repository(repo)
        self.company.set_repository(repo)
        self.lot.set_repository(repo)
        self.garment.set_repository(repo)

    def refresh_all_views(self) -> None:
        """Refresca desde SQLite las tarjetas de empresas, tabla de lotes y tabla del lote activo."""
        self.companies.refresh_from_db()
        self.company.refresh_from_db()
        self.lot.refresh_from_db()
        if self._repo is not None and self.current_empresa and self.current_lote:
            lot_sum = self._repo.get_lot_summary(self.current_empresa, self.current_lote)
            if lot_sum is not None:
                self.inspection.set_counts(
                    lot_sum.prendas, lot_sum.aprobadas, lot_sum.revision, lot_sum.rechazadas
                )
            else:
                self.inspection.set_counts(0, 0, 0, 0)

    def show_page(self, key: str) -> None:
        if key == "companies":
            self._in_lote = False
            self.companies.refresh_from_db()
            self.root_stack.setCurrentWidget(self.companies)
            return
        self.root_stack.setCurrentIndex(1)
        # "Inspección" solo existe una vez dentro de un lote
        if key in ("company",):
            self._in_lote = False
            self.company.refresh_from_db()
        elif key == "lot":
            self.lot.refresh_from_db()
        self.sidebar.button("inspection").setVisible(self._in_lote)
        self.stack.setCurrentIndex(self._index[key])
        # Lote y Prenda cuelgan de "Empresa" en el menú
        self.sidebar.set_active("company" if key in ("lot", "garment") else key)

    def _start_new_inspection(self) -> None:
        self.inspection.reset_inspection(clear_spec=False)
        self.show_page("inspection")

    def _on_session_started(self, datos: dict) -> None:
        empresa = datos.get("empresa") or self.current_empresa
        lote = datos.get("lote") or "Lote 01"
        oc = datos.get("oc") or ""
        self.current_empresa = empresa
        self.current_lote = lote
        self.current_oc = oc
        self.company.set_company(empresa)
        self.lot.set_lote(empresa, lote)
        self.inspection.set_context(empresa, lote)
        self.inspection.reset_inspection(clear_spec=True)
        self._in_lote = True
        self.refresh_all_views()
        self.show_page("inspection")

    def open_company(self, nombre: str) -> None:
        self.current_empresa = nombre
        self.company.set_company(nombre)
        self.show_page("company")

    def open_lote(self, empresa: str, lote: str) -> None:
        if (empresa, lote) != (self.current_empresa, self.current_lote):
            self.inspection.reset_inspection(clear_spec=True)
        self.current_empresa = empresa
        self.current_lote = lote
        self.inspection.set_context(empresa, lote)
        self.lot.set_lote(empresa, lote)
        self._in_lote = True
        if self._repo is not None:
            lot_sum = self._repo.get_lot_summary(empresa, lote)
            if lot_sum is not None:
                self.current_oc = lot_sum.pedido
                self.inspection.set_counts(
                    lot_sum.prendas, lot_sum.aprobadas, lot_sum.revision, lot_sum.rechazadas
                )
            else:
                self.inspection.set_counts(0, 0, 0, 0)
        self.show_page("lot")

    def open_garment(self, garment: dict, return_to: str = "lot") -> None:
        self._garment_return_page = return_to
        self.garment.set_back_label(
            "← Volver a inspección" if return_to == "inspection" else "← Volver al lote"
        )
        self.garment.set_garment(garment)
        self.show_page("garment")
