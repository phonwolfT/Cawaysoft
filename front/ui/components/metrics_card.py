from PyQt6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QFrame

class MetricsDashboard(QWidget):
    """Tarjetas de indicadores de producción (Total, Aprobadas, Revisión, Rechazadas)."""

    def __init__(self):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.card_total = self._create_card("TOTAL", "0", "#38BDF8")
        self.card_ok = self._create_card("APROBADAS", "0", "#10B981")
        self.card_review = self._create_card("REVISIÓN", "0", "#F59E0B")
        self.card_fail = self._create_card("RECHAZADAS", "0", "#EF4444")

        layout.addWidget(self.card_total)
        layout.addWidget(self.card_ok)
        layout.addWidget(self.card_review)
        layout.addWidget(self.card_fail)

        self.total_count = 0
        self.ok_count = 0
        self.review_count = 0
        self.fail_count = 0

    def _create_card(self, title: str, default_val: str, accent_color: str) -> QFrame:
        card = QFrame()
        card.setProperty("card", "true")
        card.setStyleSheet(f"border-left: 3px solid {accent_color};")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(12, 8, 12, 8)
        card_layout.setSpacing(2)

        lbl_title = QLabel(title)
        lbl_title.setStyleSheet("font-size: 10px; font-weight: bold; color: #94A3B8; letter-spacing: 1px;")

        lbl_val = QLabel(default_val)
        lbl_val.setStyleSheet(f"font-size: 20px; font-weight: bold; color: {accent_color};")

        card_layout.addWidget(lbl_title)
        card_layout.addWidget(lbl_val)
        card.lbl_val = lbl_val
        return card

    def register_result(self, status: str):
        self.total_count += 1
        if status == "APROBADO":
            self.ok_count += 1
        elif status == "REVISIÓN":
            self.review_count += 1
        else:
            self.fail_count += 1

        self.card_total.lbl_val.setText(str(self.total_count))
        self.card_ok.lbl_val.setText(str(self.ok_count))
        self.card_review.lbl_val.setText(str(self.review_count))
        self.card_fail.lbl_val.setText(str(self.fail_count))
