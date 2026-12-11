from datetime import datetime
from typing import Optional

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QDialog,
                             QComboBox, QLineEdit, QMessageBox, QGridLayout, QSizePolicy)
from PyQt6.QtCore import Qt, pyqtSignal

from ..components.page_header import PageHeader
from ..components.client_card import ClientCard
from ..components.action_button import ActionButton

_MESES_ES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def _today_str() -> str:
    now = datetime.now()
    return f"{now.day:02d} {_MESES_ES[now.month - 1]} {now.year}"


# (nombre, lotes, prendas, aprobación %, rechazadas) -> fallback si no se inyecta repositorio
DEFAULT_COMPANIES = [
    ("Textiles Andinos S.A.", 3, 18, 28, 7),
    ("Confecciones Inca", 3, 18, 11, 8),
    ("Alpaca Export SAC", 2, 12, 8, 7),
]


class NewSessionDialog(QDialog):
    """Diálogo para crear un nuevo lote de inspección (lote correlativo y fecha automáticos)."""

    _STYLE = """
        QDialog { background-color: #FFFFFF; }
        QLabel { background: transparent; color: #4B5563; font-size: 11px; }
        QLabel#Title { color: #111827; font-size: 17px; font-weight: 700; }
        QLabel#Sub { color: #4B5563; font-size: 12px; }
        QComboBox, QLineEdit {
            background-color: #EFEFEF; border: 1px solid #E5E7EB; border-radius: 10px;
            padding: 9px 12px; font-size: 13px; color: #111827;
        }
        QLineEdit[readOnly="true"] {
            background-color: #F3F4F6; color: #4B5563; border: 1px solid #E5E7EB;
        }
        QComboBox:focus, QLineEdit:focus { border: 1px solid #F97316; }
        QLineEdit[readOnly="true"]:focus { border: 1px solid #E5E7EB; }
    """

    def __init__(self, empresa: str = "", next_lote: str = "Lote 01",
                 fecha_hoy: Optional[str] = None, parent=None):
        super().__init__(parent)
        self._empresa = empresa
        self.setWindowTitle("Nuevo lote de inspección")
        self.setModal(True)
        self.setMinimumWidth(460)
        self.setStyleSheet(self._STYLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(8)

        title = QLabel("Nuevo lote de inspección")
        title.setObjectName("Title")
        sub = QLabel("El número de lote y la fecha del día se asignan automáticamente en orden.")
        sub.setObjectName("Sub")
        root.addWidget(title)
        root.addWidget(sub)
        root.addSpacing(6)

        row = QHBoxLayout()
        row.setSpacing(12)
        col_lote = QVBoxLayout()
        col_lote.setSpacing(4)
        col_lote.addWidget(QLabel("Lote"))
        self.edit_lote = QLineEdit(next_lote)
        self.edit_lote.setReadOnly(True)
        col_lote.addWidget(self.edit_lote)
        col_oc = QVBoxLayout()
        col_oc.setSpacing(4)
        col_oc.addWidget(QLabel("Fecha"))
        self.edit_oc = QLineEdit(fecha_hoy or _today_str())
        self.edit_oc.setReadOnly(True)
        col_oc.addWidget(self.edit_oc)
        row.addLayout(col_lote, 1)
        row.addLayout(col_oc, 1)
        root.addLayout(row)

        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(ActionButton("Cancelar", on_click=self.reject, variant="secondary"))
        buttons.addWidget(ActionButton("Crear", on_click=self._start, variant="primary"))
        root.addSpacing(8)
        root.addLayout(buttons)

    def _start(self) -> None:
        if not self.edit_lote.text().strip():
            self.edit_lote.setText("Lote 01")
        if not self.edit_oc.text().strip():
            self.edit_oc.setText(_today_str())
        self.accept()

    def values(self) -> dict:
        return {"empresa": self._empresa,
                "lote": self.edit_lote.text().strip() or "Lote 01",
                "oc": self.edit_oc.text().strip() or _today_str()}


class CompanyDialog(QDialog):
    """Diálogo para crear o editar el nombre de una empresa."""

    def __init__(self, nombre: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editar empresa" if nombre else "Nueva empresa")
        self.setModal(True)
        self.setMinimumWidth(420)
        self.setStyleSheet(NewSessionDialog._STYLE)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(8)
        title = QLabel(self.windowTitle())
        title.setObjectName("Title")
        root.addWidget(title)
        root.addSpacing(4)
        root.addWidget(QLabel("Nombre de la empresa"))
        self.edit_name = QLineEdit(nombre)
        self.edit_name.setPlaceholderText("Ej. Textiles Andinos S.A.")
        root.addWidget(self.edit_name)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(ActionButton("Cancelar", on_click=self.reject, variant="secondary"))
        buttons.addWidget(ActionButton("Guardar", on_click=self._save, variant="primary"))
        root.addSpacing(8)
        root.addLayout(buttons)

    def _save(self) -> None:
        if self.edit_name.text().strip():
            self.accept()

    def value(self) -> str:
        return self.edit_name.text().strip()


class CompaniesPage(QWidget):
    """Primera pantalla: tarjetas de empresas (editar / eliminar) + botones de acción.
    Se sincroniza directamente con SQLite cuando se le asigna un `repository`.
    """

    company_selected = pyqtSignal(str)
    session_started = pyqtSignal(dict)
    companies_changed = pyqtSignal(list)

    COLUMNS = 3

    def __init__(self, companies=None, repository=None, parent=None):
        super().__init__(parent)
        self._repo = repository
        self._data = []
        self._cards = {}
        self._selected: Optional[str] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(60, 40, 60, 30)
        root.setSpacing(16)
        root.addWidget(PageHeader("Empresas", "Elige una empresa para ver sus lotes de prendas."))

        self._grid_host = QWidget()
        self._grid_host.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self._grid = QGridLayout(self._grid_host)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(12)
        root.addWidget(self._grid_host)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.btn_add = ActionButton("Nueva empresa", on_click=self._add_company, variant="primary")
        self.btn_add.setFixedWidth(160)
        buttons.addStretch()
        buttons.addWidget(self.btn_add)
        buttons.addStretch()
        root.addLayout(buttons)
        root.addStretch()

        if self._repo is not None:
            self.refresh_from_db()
        else:
            self.set_companies(companies if companies is not None else DEFAULT_COMPANIES)

    # ---- repositorio / datos -----------------------------------------
    def set_repository(self, repo) -> None:
        self._repo = repo
        self.refresh_from_db()

    def refresh_from_db(self) -> None:
        if self._repo is None:
            return
        summaries = self._repo.list_companies()
        self.set_companies([s.as_tuple() for s in summaries])

    def companies(self):
        return list(self._data)

    def set_companies(self, companies) -> None:
        self._data = [tuple(c) for c in companies]
        self._rebuild()

    def _rebuild(self) -> None:
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._cards = {}
        if not self._data:
            empty = QLabel("Aún no hay empresas registradas. Haz clic en «Nueva empresa» para comenzar.")
            empty.setStyleSheet("color: #6B7280; font-size: 13px; padding: 28px 4px; background: transparent;")
            self._grid.addWidget(empty, 0, 0, 1, self.COLUMNS)
            self._selected = None
            return
        for i, (nombre, lotes, prendas, aprob, rech) in enumerate(self._data):
            card = ClientCard(nombre, lotes, prendas, aprob, rech)
            card.clicked.connect(lambda n=nombre: self.select_company(n))
            card.edit_clicked.connect(lambda n=nombre: self._edit_company(n))
            card.delete_clicked.connect(lambda n=nombre: self._delete_company(n))
            self._cards[nombre] = card
            self._grid.addWidget(card, i // self.COLUMNS, i % self.COLUMNS, Qt.AlignmentFlag.AlignTop)
        for c in range(self.COLUMNS):
            self._grid.setColumnStretch(c, 1)
        if self._selected in self._cards:
            self._cards[self._selected].set_selected(True)
        else:
            self._selected = None

    def _changed(self) -> None:
        if self._repo is not None:
            self.refresh_from_db()
        else:
            self._rebuild()
        self.companies_changed.emit(self.companies())

    # ---- acciones ----------------------------------------------------
    def select_company(self, nombre: str) -> None:
        self._selected = nombre
        for n, card in self._cards.items():
            card.set_selected(n == nombre)
        self.company_selected.emit(nombre)

    def _add_company(self) -> None:
        dlg = CompanyDialog("", self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            nombre = dlg.value()
            if any(nombre.lower() == k.lower() for k in self._cards):
                QMessageBox.warning(self, "Empresa duplicada", f"Ya existe «{nombre}».")
                return
            if self._repo is not None:
                self._repo.create_company(nombre)
            else:
                self._data.append((nombre, 0, 0, 0, 0))
            self._changed()

    def _edit_company(self, nombre: str) -> None:
        dlg = CompanyDialog(nombre, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        nuevo = dlg.value()
        if nuevo.lower() != nombre.lower() and any(nuevo.lower() == k.lower() for k in self._cards):
            QMessageBox.warning(self, "Empresa duplicada", f"Ya existe «{nuevo}».")
            return
        if self._repo is not None:
            self._repo.rename_company(nombre, nuevo)
        else:
            self._data = [(nuevo,) + c[1:] if c[0] == nombre else c for c in self._data]
        if self._selected == nombre:
            self._selected = nuevo
        self._changed()

    def _delete_company(self, nombre: str) -> None:
        detail = ""
        if self._repo is not None:
            summary = self._repo.get_company_summary(nombre)
            if summary is not None and (summary.lotes or summary.prendas):
                detail = (
                    f"\n\nSe eliminarán permanentemente {summary.lotes} lote(s), "
                    f"{summary.prendas} prenda(s), sus imágenes y reportes PDF."
                )
        r = QMessageBox.question(
            self,
            "Eliminar empresa",
            f"¿Eliminar «{nombre}»? Esta acción no se puede deshacer.{detail}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if r != QMessageBox.StandardButton.Yes:
            return
        if self._repo is not None:
            self._repo.delete_company(nombre)
            try:
                from back.db.storage import MediaStorage
                MediaStorage().delete_company_media(nombre)
            except Exception:
                pass
        else:
            self._data = [c for c in self._data if c[0] != nombre]
        self._changed()
