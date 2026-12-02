from PyQt6.QtWidgets import QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, QHeaderView
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtCore import Qt

class MeasurementsTable(QWidget):
    """Tabla de control de calidad con desglose Frontal, Posterior, Promedio y Tolerancias."""

    HEADERS = ["PARÁMETRO", "FRONTAL", "POSTERIOR", "PROMEDIO", "REFERENCIA", "ESTADO"]

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.table = QTableWidget()
        self.table.setColumnCount(len(self.HEADERS))
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        layout.addWidget(self.table)

    def apply_light_theme(self):
        """Estilo claro (nuevo diseño). No afecta al estilo oscuro por defecto."""
        self.table.setAlternatingRowColors(False)
        self.table.setShowGrid(False)
        self.table.setHorizontalHeaderLabels([h.capitalize() for h in self.HEADERS])
        self.table.setStyleSheet("""
            QTableWidget { background: transparent; border: none; color: #111827; font-size: 11px; }
            QTableWidget::item { padding: 4px; border-bottom: 1px solid #F0F0F0; }
            QHeaderView::section {
                background: transparent; color: #111827; font-weight: 500;
                border: none; border-bottom: 1px solid #E5E7EB; padding: 6px;
            }
        """)

    def update_measurements(self, details: dict, metrics_frontal: dict = None, metrics_posterior: dict = None):
        """Llena la tabla con Frontal, Posterior, Promedio y Evaluación de Tolerancias."""
        self.table.setRowCount(0)
        if not details:
            return

        font_bold = QFont()
        font_bold.setBold(True)

        for row_idx, (name, data) in enumerate(details.items()):
            self.table.insertRow(row_idx)

            # 0. Nombre del parámetro
            item_name = QTableWidgetItem(name)
            self.table.setItem(row_idx, 0, item_name)

            # 1. Medida Frontal
            val_f = metrics_frontal.get(name, 0.0) if metrics_frontal else data['valor']
            item_f = QTableWidgetItem(f"{val_f:.2f} cm")
            item_f.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row_idx, 1, item_f)

            # 2. Medida Posterior
            val_p = metrics_posterior.get(name, 0.0) if metrics_posterior else data['valor']
            item_p = QTableWidgetItem(f"{val_p:.2f} cm")
            item_p.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row_idx, 2, item_p)

            # 3. Promedio Final (Destacado)
            item_val = QTableWidgetItem(f"{data['valor']:.2f} cm")
            item_val.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_val.setFont(font_bold)
            item_val.setForeground(QColor("#38BDF8"))
            self.table.setItem(row_idx, 3, item_val)

            # 4. Referencia ± Tol
            if 'referencia' in data and data['referencia'] is not None:
                ref_str = f"{data['referencia']:.1f} ± {data.get('tolerancia', 0.0):.1f} cm"
            else:
                ref_str = "—"
            item_ref = QTableWidgetItem(ref_str)
            item_ref.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row_idx, 4, item_ref)

            # 5. Estado Semáforo
            passed = data["aprobado"]
            status_text = "✅ APROBADO" if passed else "❌ FUERA"
            item_status = QTableWidgetItem(status_text)
            item_status.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_status.setFont(font_bold)
            if not passed:
                item_status.setForeground(QColor("#EF4444"))
            else:
                item_status.setForeground(QColor("#10B981"))
            self.table.setItem(row_idx, 5, item_status)
