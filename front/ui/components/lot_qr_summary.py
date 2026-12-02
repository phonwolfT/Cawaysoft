from PyQt6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QLabel, QProgressBar
from PyQt6.QtCore import pyqtSignal

from .action_button import ActionButton


class LotQrSummaryCard(QFrame):
    """Sección inferior del lote: resumen estadístico (aceptadas, revisión, rechazadas)
    y botón para abrir el Reporte PDF del lote donde sale cada prenda con su QR al costado.
    """

    open_lot_report_clicked = pyqtSignal()

    _STYLE = """
        QFrame#LotQrSummaryCard {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 14px;
        }
        QFrame#LotQrSummaryCard QLabel { background: transparent; border: none; }
        QProgressBar {
            background-color: #EEEEEE;
            border: none;
            border-radius: 4px;
        }
        QProgressBar::chunk {
            background-color: #F97316;
            border-radius: 4px;
        }
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("LotQrSummaryCard")
        self.setStyleSheet(self._STYLE)

        root = QHBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(20)

        left = QVBoxLayout()
        left.setSpacing(8)

        self._lbl_title = QLabel("Resumen estadístico y códigos QR del lote")
        self._lbl_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #111827;")
        self._lbl_sub = QLabel(
            "Balance de prendas aceptadas y rechazadas. El reporte PDF incluye el código de cada prenda con su QR al costado para estampado."
        )
        self._lbl_sub.setStyleSheet("font-size: 12px; color: #6B7280;")
        left.addWidget(self._lbl_title)
        left.addWidget(self._lbl_sub)

        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setTextVisible(False)
        self._bar.setFixedHeight(8)
        left.addWidget(self._bar)

        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(18)
        self._lbl_accepted = QLabel("Aceptadas: 0 (0%)")
        self._lbl_accepted.setStyleSheet("font-size: 12px; font-weight: 700; color: #111827;")
        self._lbl_review = QLabel("En revisión: 0 (0%)")
        self._lbl_review.setStyleSheet("font-size: 12px; font-weight: 600; color: #D97706;")
        self._lbl_rejected = QLabel("Rechazadas: 0 (0%)")
        self._lbl_rejected.setStyleSheet("font-size: 12px; font-weight: 700; color: #EA580C;")
        metrics_row.addWidget(self._lbl_accepted)
        metrics_row.addWidget(self._lbl_review)
        metrics_row.addWidget(self._lbl_rejected)
        metrics_row.addStretch()
        left.addLayout(metrics_row)

        root.addLayout(left, 1)

        self.btn_report = ActionButton(
            "Generar reporte del lote",
            on_click=self.open_lot_report_clicked.emit,
            variant="primary",
        )
        root.addWidget(self.btn_report)

    def update_summary(
        self,
        empresa: str,
        lote: str,
        total: int,
        aprobadas: int,
        revision: int,
        rechazadas: int,
        **_kwargs,
    ) -> None:
        pct_ok = round(100 * aprobadas / total) if total > 0 else 0
        pct_rev = round(100 * revision / total) if total > 0 else 0
        pct_fail = round(100 * rechazadas / total) if total > 0 else 0

        self._lbl_title.setText(f"Estadísticas de calidad y QRs por prenda · {lote} ({empresa})")
        self._bar.setValue(pct_ok)
        self._lbl_accepted.setText(f"Aceptadas: {aprobadas} ({pct_ok}%)")
        self._lbl_review.setText(f"En revisión: {revision} ({pct_rev}%)")
        self._lbl_rejected.setText(f"Rechazadas: {rechazadas} ({pct_fail}%)")
