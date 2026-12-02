from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QFrame, QProgressBar, QPushButton, QDialog)
from PyQt6.QtCore import Qt, pyqtSignal

from ..components.page_header import PageHeader
from ..components.stat_card import StatCard
from ..components.action_button import ActionButton
from .companies_page import NewSessionDialog

# lote, pedido, prendas, aprobadas, revisión, rechazadas -> fallback si no hay repositorio
DEMO_LOTES = {
    "Textiles Andinos S.A.": [
        ("Lote 06", "OC-2026-106", 6, 3, 1, 2),
        ("Lote 03", "OC-2026-103", 6, 1, 3, 2),
        ("Lote 01", "OC-2026-101", 6, 1, 2, 3),
    ],
    "Confecciones Inca": [
        ("Lote 05", "OC-2026-205", 6, 1, 3, 2),
        ("Lote 02", "OC-2026-202", 6, 1, 2, 3),
        ("Lote 01", "OC-2026-201", 6, 0, 3, 3),
    ],
    "Alpaca Export SAC": [
        ("Lote 02", "OC-2026-302", 6, 1, 2, 3),
        ("Lote 01", "OC-2026-301", 6, 0, 2, 4),
    ],
}

_HEADERS = ["Lote", "Fecha", "Prendas", "Aprobadas", "Revisión", "Rechazadas", "Aprobación"]
_COL_STRETCH = [2, 3, 2, 2, 2, 2, 4]


class _LoteRow(QWidget):
    clicked = pyqtSignal()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(e)


class CompanyPage(QWidget):
    """Pantalla "Empresa": resumen y tabla de lotes de la empresa elegida (conectada a SQLite)."""

    lote_selected = pyqtSignal(str, str)
    back_requested = pyqtSignal()
    session_started = pyqtSignal(dict)

    def __init__(self, repository=None, parent=None):
        super().__init__(parent)
        self._repo = repository
        self._company = ""
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        # Migas de pan: Unidades productivas › Empresa
        crumbs = QHBoxLayout()
        crumbs.setSpacing(4)
        self._btn_back = QPushButton("Unidades productivas")
        self._btn_back.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_back.setFlat(True)
        self._btn_back.setStyleSheet(
            "QPushButton { color: #F97316; font-size: 12px; border: none; background: transparent; padding: 0; }"
            "QPushButton:hover { text-decoration: underline; }")
        self._btn_back.clicked.connect(self.back_requested.emit)
        self._lbl_crumb = QLabel("")
        self._lbl_crumb.setStyleSheet("color: #F97316; font-size: 12px; background: transparent;")
        sep = QLabel("›")
        sep.setStyleSheet("color: #9CA3AF; font-size: 12px; background: transparent;")
        crumbs.addWidget(self._btn_back)
        crumbs.addWidget(sep)
        crumbs.addWidget(self._lbl_crumb)
        crumbs.addStretch()
        root.addLayout(crumbs)

        top_row = QHBoxLayout()
        self._header = PageHeader("Empresa", "Lotes de prendas de esta empresa. Abre uno para ver sus prendas.")
        self.btn_new = ActionButton("Nueva inspección", on_click=self._open_session_dialog)
        self.btn_new.setFixedWidth(170)
        top_row.addWidget(self._header, 1)
        top_row.addWidget(self.btn_new, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(top_row)

        stats = QHBoxLayout()
        stats.setSpacing(12)
        self.card_total = StatCard("Total", 0, accent="#F97316")
        self.card_ok = StatCard("Aprobadas", 0, accent="#111111")
        self.card_review = StatCard("Revisión", 0, accent="#F97316")
        self.card_fail = StatCard("Rechazadas", 0, accent="#F97316")
        for c in (self.card_total, self.card_ok, self.card_review, self.card_fail):
            stats.addWidget(c)
        root.addLayout(stats)

        self._table = QFrame()
        self._table.setObjectName("LotesTable")
        self._table.setStyleSheet(
            "QFrame#LotesTable { background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 14px; }")
        self._table_l = QVBoxLayout(self._table)
        self._table_l.setContentsMargins(14, 10, 14, 10)
        self._table_l.setSpacing(0)
        root.addWidget(self._table)
        root.addStretch()

    # ---- API ---------------------------------------------------------
    def set_repository(self, repo) -> None:
        self._repo = repo
        if self._company:
            self.refresh_from_db()

    def refresh_from_db(self) -> None:
        if self._company:
            self.set_company(self._company)

    def company(self) -> str:
        return self._company

    def set_company(self, nombre: str, lotes=None) -> None:
        self._company = nombre
        self._lbl_crumb.setText(nombre)
        self._header.set_title(nombre)
        if lotes is None and self._repo is not None:
            lotes = [s.as_tuple() for s in self._repo.list_lots(nombre)]
        elif lotes is None:
            lotes = DEMO_LOTES.get(nombre, [])
        self._fill(lotes)

    def _open_session_dialog(self) -> None:
        if not self._company:
            return
        if self._repo is not None:
            next_lote, fecha_hoy = self._repo.next_lot_defaults(self._company)
        else:
            next_lote, fecha_hoy = "Lote 01", None
        dlg = NewSessionDialog(empresa=self._company, next_lote=next_lote,
                               fecha_hoy=fecha_hoy, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            vals = dlg.values()
            if self._repo is not None:
                self._repo.ensure_lot(vals["empresa"], vals["lote"], vals["oc"])
                self.refresh_from_db()
            self.session_started.emit(vals)

    # ---- interno -----------------------------------------------------
    def _line(self) -> QFrame:
        f = QFrame()
        f.setFixedHeight(1)
        f.setStyleSheet("background: #E5E7EB; border: none;")
        return f

    def _row_layout(self, host: QWidget) -> QHBoxLayout:
        lay = QHBoxLayout(host)
        lay.setContentsMargins(4, 10, 4, 10)
        lay.setSpacing(8)
        return lay

    def _cell(self, text, bold=False, color="#111827") -> QLabel:
        lbl = QLabel(str(text))
        lbl.setStyleSheet(f"font-size: 12px; color: {color}; background: transparent; border: none;"
                          + (" font-weight: 700;" if bold else ""))
        return lbl

    def _fill(self, lotes) -> None:
        while self._table_l.count():
            item = self._table_l.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        head = QWidget()
        hl = self._row_layout(head)
        for i, h in enumerate(_HEADERS):
            hl.addWidget(self._cell(h, color="#6B7280"), _COL_STRETCH[i])
        hl.addWidget(self._cell("", color="#6B7280"))  # hueco de la flecha
        self._table_l.addWidget(head)
        self._table_l.addWidget(self._line())

        if not lotes:
            empty = QLabel("Esta empresa aún no tiene lotes.")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet("color: #6B7280; font-size: 12px; padding: 22px; background: transparent;")
            self._table_l.addWidget(empty)

        tot = ok_t = rev_t = rech_t = 0
        for lote, pedido, prendas, ok, rev, rech in lotes:
            tot += prendas
            ok_t += ok
            rev_t += rev
            rech_t += rech
            row = _LoteRow()
            row.setCursor(Qt.CursorShape.PointingHandCursor)
            row.clicked.connect(lambda l=lote: self.lote_selected.emit(self._company, l))
            rl = self._row_layout(row)
            vals = [self._cell(lote, bold=True), self._cell(pedido), self._cell(prendas),
                    self._cell(ok), self._cell(rev), self._cell(rech)]
            for i, w in enumerate(vals):
                rl.addWidget(w, _COL_STRETCH[i])
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            bar.setFixedHeight(6)
            bar.setValue(round(100 * ok / prendas) if prendas else 0)
            bar.setStyleSheet(
                "QProgressBar { background: #EEEEEE; border: none; border-radius: 3px; }"
                "QProgressBar::chunk { background: #F97316; border-radius: 3px; }")
            rl.addWidget(bar, _COL_STRETCH[6])
            rl.addWidget(self._cell("›", color="#6B7280"))
            self._table_l.addWidget(row)
            self._table_l.addWidget(self._line())

        self.card_total.set_value(tot)
        self.card_ok.set_value(ok_t)
        self.card_review.set_value(rev_t)
        self.card_fail.set_value(rech_t)
