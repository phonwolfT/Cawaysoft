from typing import Iterable

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame
from PyQt6.QtCore import Qt, pyqtSignal

from ..components.page_header import PageHeader
from ..components.section_card import SectionCard
from ..components.action_button import ActionButton


class _ReportRow(QWidget):
    def __init__(self, name: str, date: str, path: str, on_open):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 6, 0, 6)
        lay.setSpacing(12)
        badge = QLabel("PDF")
        badge.setFixedSize(34, 34)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet("background-color: #F97316; color: #FFFFFF; font-size: 9px; font-weight: 700; border-radius: 6px;")
        texts = QVBoxLayout()
        texts.setSpacing(0)
        lbl_name = QLabel(name)
        lbl_name.setStyleSheet("font-size: 12px; color: #111827; background: transparent;")
        lbl_date = QLabel(date)
        lbl_date.setStyleSheet("font-size: 9px; color: #6B7280; background: transparent;")
        texts.addWidget(lbl_name)
        texts.addWidget(lbl_date)
        btn = ActionButton("Abrir", on_click=lambda: on_open(path), variant="secondary")
        lay.addWidget(badge)
        lay.addLayout(texts, 1)
        lay.addWidget(btn)


class ReportsPage(QWidget):
    """Pantalla "Reportes PDF". Por ahora solo la pantalla (sin generar ni abrir PDFs).

        page.set_reports([{"name": "Reporte_prenda_0001.pdf", "date": "25 nov 2026, 10:31", "path": "..."}])
        page.open_requested.connect(lambda path: ...)
    """

    open_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)
        root.addWidget(PageHeader("Reportes PDF", "Documentos generados. Se abren en el navegador predeterminado."))

        self._card = SectionCard()
        self._list = QVBoxLayout()
        self._list.setSpacing(0)
        self._card.body.addLayout(self._list)
        root.addWidget(self._card)
        root.addStretch()
        self.set_reports([])

    def set_reports(self, reports: Iterable[dict]) -> None:
        while self._list.count():
            item = self._list.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        reports = list(reports)
        if not reports:
            lbl = QLabel("Aún no hay reportes generados.")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("font-size: 11px; color: #4B5563; padding: 28px;")
            self._list.addWidget(lbl)
            return
        for i, r in enumerate(reports):
            if i:
                sep = QFrame()
                sep.setFixedHeight(1)
                sep.setStyleSheet("background-color: #EEEEEE; border: none;")
                self._list.addWidget(sep)
            self._list.addWidget(_ReportRow(r.get("name", ""), r.get("date", ""), r.get("path", ""),
                                            self.open_requested.emit))
