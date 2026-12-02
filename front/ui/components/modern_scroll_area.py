from PyQt6.QtWidgets import QScrollArea, QFrame

SCROLLBAR_QSS = """
    QScrollBar:vertical {
        background: transparent; width: 12px; margin: 4px 2px 4px 2px;
    }
    QScrollBar::handle:vertical {
        background: #C9CCD1; border-radius: 4px; min-height: 48px;
    }
    QScrollBar::handle:vertical:hover   { background: #9CA3AF; }
    QScrollBar::handle:vertical:pressed { background: #F97316; }

    QScrollBar:horizontal {
        background: transparent; height: 12px; margin: 2px 4px 2px 4px;
    }
    QScrollBar::handle:horizontal {
        background: #C9CCD1; border-radius: 4px; min-width: 48px;
    }
    QScrollBar::handle:horizontal:hover   { background: #9CA3AF; }
    QScrollBar::handle:horizontal:pressed { background: #F97316; }

    QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; background: none; border: none; }
    QScrollBar::add-page, QScrollBar::sub-page { background: none; }
"""


class ModernScrollArea(QScrollArea):
    """Área con scroll de diseño limpio: barra delgada, redondeada, sin flechas.

    El tirador es gris suave, se oscurece al pasar el mouse y se pone naranja al arrastrar.

        scroll = ModernScrollArea(content_widget)
    """

    def __init__(self, widget=None, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
            + SCROLLBAR_QSS
        )
        if widget is not None:
            self.setWidget(widget)
