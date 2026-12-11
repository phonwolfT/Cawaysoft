from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
                             QLineEdit, QPushButton, QMessageBox)
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtCore import Qt, QUrl, QThread, pyqtSignal

from back.qr.generator import QRService
from back.qr.lot_report import LotReportGenerator

from ..components.page_header import PageHeader
from ..components.stat_card import StatCard
from ..components.action_button import ActionButton
from ..components.option_selector import OptionSelector
from ..components.lot_qr_summary import LotQrSummaryCard
from .company_page import DEMO_LOTES

PAGE_SIZE = 6
_HEADERS = ["ID", "Fecha", "Lote", "Género / talla", "Huecos", "P. corridos", "Estado"]
_STRETCH = [2, 4, 2, 4, 2, 2, 3]

_BADGE = {  # estado -> (fondo, texto)
    "Aprobada": ("#111111", "#FFFFFF"),
    "Revisión": ("#FDBA74", "#7C2D12"),
    "Rechazada": ("#F97316", "#111111"),
}

_GENEROS = ["Masculino", "Femenino", "Femenino", "Masculino", "Femenino", "Femenino"]
_TALLAS = ["L", "XL", "XS", "S", "M", "L"]
_HUECOS = {"Aprobada": [0, 3, 1], "Revisión": [5, 4], "Rechazada": [10, 8, 12]}
_CORRIDOS = {"Aprobada": [8, 10, 1], "Revisión": [19, 15], "Rechazada": [30, 21, 25]}


def demo_garments(empresa: str, lote: str):
    """Prendas de ejemplo de un lote (fallback si no hay repositorio SQLite)."""
    row = next((l for l in DEMO_LOTES.get(empresa, []) if l[0] == lote), None)
    if row is None:
        return []
    _, _pedido, _n, ok, rev, rech = row
    estados = ["Aprobada"] * ok + ["Revisión"] * rev + ["Rechazada"] * rech
    base = int(lote.split()[-1]) * 6 if lote.split()[-1].isdigit() else 0
    out = []
    for i, est in enumerate(estados):
        k = len(estados) - 1 - i
        out.append({
            "id": f"P-{base - 5 + k:04d}",
            "fecha": f"27 nov 2026, 15:{(k * 7) % 60:02d}",
            "empresa": empresa,
            "lote": lote,
            "genero": _GENEROS[i % 6],
            "talla": _TALLAS[i % 6],
            "huecos": _HUECOS[est][i % len(_HUECOS[est])],
            "corridos": _CORRIDOS[est][i % len(_CORRIDOS[est])],
            "estado": est,
        })
    out.sort(key=lambda g: g["id"], reverse=True)
    return out


def status_badge(estado: str) -> QLabel:
    bg, fg = _BADGE.get(estado, ("#E5E7EB", "#111827"))
    lbl = QLabel(estado)
    lbl.setStyleSheet(f"background: {bg}; color: {fg}; font-size: 11px; font-weight: 700;"
                      " border-radius: 6px; padding: 3px 10px;")
    return lbl


def qr_inline_button(on_click) -> QPushButton:
    """Botón compacto [QR] para cada fila de prenda."""
    btn = QPushButton("QR")
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setToolTip("Ver o descargar QR de validación de esta prenda")
    btn.setStyleSheet("""
        QPushButton {
            background-color: #FFF7ED;
            color: #EA580C;
            border: 1px solid #FDBA74;
            border-radius: 6px;
            font-size: 11px;
            font-weight: 700;
            padding: 2px 8px;
        }
        QPushButton:hover {
            background-color: #F97316;
            color: #FFFFFF;
            border-color: #F97316;
        }
    """)
    btn.clicked.connect(lambda _c=False: on_click())
    return btn


class _Row(QWidget):
    clicked = pyqtSignal()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(e)


class _LotPdfWorker(QThread):
    finished_ok = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, generator: LotReportGenerator, lot_sum, garments, parent=None):
        super().__init__(parent)
        self._gen = generator
        self._lot_sum = lot_sum
        self._garments = garments

    def run(self):
        try:
            pdf_path = self._gen.generate_lot_pdf(self._lot_sum, self._garments)
            self.finished_ok.emit(pdf_path)
        except Exception as e:
            self.failed.emit(str(e))


class LotPage(QWidget):
    """Pantalla "Lote": resumen, filtros, tabla de prendas con botón [QR] individual
    y tarjeta inferior con estadísticas de aceptación/rechazo + QR del reporte general del lote.
    """

    garment_selected = pyqtSignal(dict)
    new_inspection_requested = pyqtSignal()
    companies_requested = pyqtSignal()
    company_requested = pyqtSignal(str)

    def __init__(self, repository=None, parent=None):
        super().__init__(parent)
        self._repo = repository
        self._qr_service = QRService()
        self._lot_report_gen = LotReportGenerator()
        self._pdf_worker = None
        self._empresa = ""
        self._lote = ""
        self._all = []
        self._use_explicit_list = False
        self._page = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        # Migas: Unidades productivas › Empresa › Lote
        crumbs = QHBoxLayout()
        crumbs.setSpacing(4)
        self._b_units = self._crumb_button("Unidades productivas", self.companies_requested.emit)
        self._b_company = self._crumb_button("", lambda: self.company_requested.emit(self._empresa))
        self._l_lote = QLabel("")
        self._l_lote.setStyleSheet("color: #111827; font-size: 12px; font-weight: 700; background: transparent;")
        crumbs.addWidget(self._b_units)
        crumbs.addWidget(self._sep())
        crumbs.addWidget(self._b_company)
        crumbs.addWidget(self._sep())
        crumbs.addWidget(self._l_lote)
        crumbs.addStretch()
        root.addLayout(crumbs)

        self._header = PageHeader("Lote", "Abre una prenda para ver su detalle completo o descarga su QR de estampado.")
        root.addWidget(self._header)

        stats = QHBoxLayout()
        stats.setSpacing(12)
        self.card_total = StatCard("Total", 0, accent="#F97316")
        self.card_ok = StatCard("Aprobadas", 0, accent="#111111")
        self.card_review = StatCard("Revisión", 0, accent="#F97316")
        self.card_fail = StatCard("Rechazadas", 0, accent="#F97316")
        for c in (self.card_total, self.card_ok, self.card_review, self.card_fail):
            stats.addWidget(c)
        root.addLayout(stats)

        # Tarjeta de la tabla
        box = QFrame()
        box.setObjectName("LotBox")
        box.setStyleSheet("QFrame#LotBox { background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 14px; }")
        bl = QVBoxLayout(box)
        bl.setContentsMargins(14, 14, 14, 12)
        bl.setSpacing(8)

        tools = QHBoxLayout()
        tools.setSpacing(10)
        self._search = QLineEdit()
        self._search.setPlaceholderText("Buscar por ID o lote")
        self._search.setFixedWidth(210)
        self._search.setStyleSheet(
            "QLineEdit { background: #EFEFEF; border: 1px solid #E5E7EB; border-radius: 10px;"
            " padding: 8px 12px; font-size: 12px; color: #111827; }"
            "QLineEdit:focus { border: 1px solid #F97316; }")
        self._search.textChanged.connect(self._filters_changed)
        self._filter = OptionSelector(["Todas", "Aprobada", "Revisión", "Rechazada"], selected="Todas")
        self._filter.setFixedWidth(330)
        self._filter.changed.connect(self._filters_changed)
        btn_new = ActionButton("Nueva inspección", on_click=self.new_inspection_requested.emit)
        tools.addWidget(self._search)
        tools.addWidget(self._filter)
        tools.addStretch()
        tools.addWidget(btn_new)
        bl.addLayout(tools)

        self._rows = QVBoxLayout()
        self._rows.setSpacing(0)
        bl.addLayout(self._rows)

        foot = QHBoxLayout()
        self._lbl_count = QLabel("")
        self._lbl_count.setStyleSheet("color: #6B7280; font-size: 12px; background: transparent;")
        self._btn_prev = ActionButton("Anterior", on_click=lambda: self._go(-1), variant="secondary")
        self._btn_next = ActionButton("Siguiente", on_click=lambda: self._go(1), variant="secondary")
        foot.addWidget(self._lbl_count)
        foot.addStretch()
        foot.addWidget(self._btn_prev)
        foot.addWidget(self._btn_next)
        bl.addLayout(foot)

        root.addWidget(box)

        # ---- Parte final: Estadísticas de aceptadas/rechazadas + QR del link del lote ----
        self.qr_summary_card = LotQrSummaryCard()
        self.qr_summary_card.open_lot_report_clicked.connect(self._open_consolidated_lot_pdf)
        root.addWidget(self.qr_summary_card)

        root.addStretch()

    # ---- helpers de UI -----------------------------------------------
    def _crumb_button(self, text, fn) -> QPushButton:
        b = QPushButton(text)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFlat(True)
        b.setStyleSheet("QPushButton { color: #F97316; font-size: 12px; border: none;"
                        " background: transparent; padding: 0; } QPushButton:hover { text-decoration: underline; }")
        b.clicked.connect(lambda _c=False: fn())
        return b

    def _sep(self) -> QLabel:
        s = QLabel("›")
        s.setStyleSheet("color: #9CA3AF; font-size: 12px; background: transparent;")
        return s

    def _cell(self, text, bold=False, color="#111827") -> QLabel:
        lbl = QLabel(str(text))
        lbl.setStyleSheet(f"font-size: 12px; color: {color}; background: transparent; border: none;"
                          + (" font-weight: 700;" if bold else ""))
        return lbl

    def _line(self) -> QFrame:
        f = QFrame()
        f.setFixedHeight(1)
        f.setStyleSheet("background: #E5E7EB; border: none;")
        return f

    # ---- API ---------------------------------------------------------
    def set_repository(self, repo) -> None:
        self._repo = repo
        if self._empresa and self._lote:
            self.refresh_from_db()

    def current_context(self):
        return self._empresa, self._lote

    def refresh_from_db(self) -> None:
        if not (self._empresa and self._lote):
            return
        self._update_stats()
        self._render()

    def set_lote(self, empresa: str, lote: str, garments=None) -> None:
        self._empresa, self._lote = empresa, lote
        self._b_company.setText(empresa)
        self._l_lote.setText(lote)
        self._header.set_title(f"{lote} · {empresa}")
        self._use_explicit_list = garments is not None
        if garments is not None:
            self._all = list(garments)
        elif self._repo is None:
            self._all = demo_garments(empresa, lote)
        else:
            self._all = []

        self._search.blockSignals(True)
        self._search.clear()
        self._search.blockSignals(False)
        self._filter.set_value("Todas")
        self._page = 0
        self._update_stats()
        self._render()

    def _update_stats(self) -> None:
        tot = ok = rev = fail = 0
        if self._repo is not None and not self._use_explicit_list:
            summary = self._repo.get_lot_summary(self._empresa, self._lote)
            if summary is not None:
                tot = summary.prendas
                ok = summary.aprobadas
                rev = summary.revision
                fail = summary.rechazadas
        else:
            tot = len(self._all)
            ok = sum(1 for g in self._all if g["estado"] == "Aprobada")
            rev = sum(1 for g in self._all if g["estado"] == "Revisión")
            fail = sum(1 for g in self._all if g["estado"] == "Rechazada")

        self.card_total.set_value(tot)
        self.card_ok.set_value(ok)
        self.card_review.set_value(rev)
        self.card_fail.set_value(fail)

        if self._empresa and self._lote:
            self.qr_summary_card.update_summary(
                empresa=self._empresa,
                lote=self._lote,
                total=tot,
                aprobadas=ok,
                revision=rev,
                rechazadas=fail,
            )

    def _open_consolidated_lot_pdf(self) -> None:
        if not (self._empresa and self._lote and self._repo is not None):
            return
        if self._pdf_worker is not None and self._pdf_worker.isRunning():
            return
        lot_sum = self._repo.get_lot_summary(self._empresa, self._lote)
        if lot_sum is None:
            return
        all_garments = self._repo.query_garments(self._empresa, self._lote, page=0, page_size=5000).items
        self.qr_summary_card.setEnabled(False)
        self._pdf_worker = _LotPdfWorker(self._lot_report_gen, lot_sum, all_garments, parent=self)
        self._pdf_worker.finished_ok.connect(self._on_lot_pdf_ready)
        self._pdf_worker.failed.connect(self._on_lot_pdf_error)
        self._pdf_worker.start()

    def _on_lot_pdf_ready(self, pdf_path: str) -> None:
        self.qr_summary_card.setEnabled(True)
        if pdf_path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(pdf_path))

    def _on_lot_pdf_error(self, msg: str) -> None:
        self.qr_summary_card.setEnabled(True)
        QMessageBox.warning(self, "Error generando PDF del lote", f"No se pudo generar el reporte:\n{msg}")

    # ---- tabla -------------------------------------------------------
    def _filtered(self):
        if self._repo is not None and not self._use_explicit_list:
            res = self._repo.query_garments(
                company_name=self._empresa,
                lot_code=self._lote,
                estado=self._filter.value() or "Todas",
                search=self._search.text().strip(),
                page=0,
                page_size=1000,
            )
            return [r.as_dict() for r in res.items]
        q = self._search.text().strip().lower()
        f = self._filter.value() or "Todas"
        return [g for g in self._all
                if (f == "Todas" or g["estado"] == f)
                and (not q or q in g["id"].lower() or q in g["lote"].lower())]

    def _filters_changed(self, *_):
        self._page = 0
        self._render()

    def _go(self, d: int) -> None:
        self._page += d
        self._render()

    def _render(self) -> None:
        while self._rows.count():
            item = self._rows.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if self._repo is not None and not self._use_explicit_list:
            page_res = self._repo.query_garments(
                company_name=self._empresa,
                lot_code=self._lote,
                estado=self._filter.value() or "Todas",
                search=self._search.text().strip(),
                page=self._page,
                page_size=PAGE_SIZE,
            )
            total_items = page_res.total
            pages = page_res.total_pages
            self._page = page_res.page
            chunk = [r.as_dict() for r in page_res.items]
        else:
            items = self._filtered()
            total_items = len(items)
            pages = max(1, -(-total_items // PAGE_SIZE))
            self._page = max(0, min(self._page, pages - 1))
            chunk = items[self._page * PAGE_SIZE:(self._page + 1) * PAGE_SIZE]

        head = QWidget()
        hl = QHBoxLayout(head)
        hl.setContentsMargins(4, 8, 4, 8)
        for i, h in enumerate(_HEADERS):
            hl.addWidget(self._cell(h, color="#6B7280"), _STRETCH[i])
        hl.addWidget(self._cell(""))
        self._rows.addWidget(head)
        self._rows.addWidget(self._line())

        if not chunk:
            empty = QLabel("Sin prendas para mostrar.")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet("color: #6B7280; font-size: 12px; padding: 24px; background: transparent;")
            self._rows.addWidget(empty)

        for g in chunk:
            row = _Row()
            row.setCursor(Qt.CursorShape.PointingHandCursor)
            row.clicked.connect(lambda g=g: self.garment_selected.emit(g))
            rl = QHBoxLayout(row)
            rl.setContentsMargins(4, 9, 4, 9)
            cells = [self._cell(g["id"], bold=True), self._cell(g["fecha"]), self._cell(g["lote"]),
                     self._cell(f'{g["genero"]} · {g["talla"]}'),
                     self._cell(g["huecos"]), self._cell(g["corridos"])]
            for i, w in enumerate(cells):
                rl.addWidget(w, _STRETCH[i])
            badge_box = QHBoxLayout()
            badge_box.addWidget(status_badge(g["estado"]))
            badge_box.addStretch()
            rl.addLayout(badge_box, _STRETCH[6])
            rl.addWidget(self._cell("›", color="#6B7280"))
            self._rows.addWidget(row)
            self._rows.addWidget(self._line())

        a = self._page * PAGE_SIZE + 1 if total_items else 0
        b = self._page * PAGE_SIZE + len(chunk)
        self._lbl_count.setText(f"{a}–{b} de {total_items}")
        self._btn_prev.setEnabled(self._page > 0)
        self._btn_next.setEnabled(self._page < pages - 1)
