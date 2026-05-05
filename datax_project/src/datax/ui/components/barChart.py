from PyQt6.QtWidgets import QWidget, QSizePolicy
from PyQt6.QtGui import QPainter, QColor
from PyQt6.QtCore import Qt, QRectF  # <-- AJOUT DE QRectF ICI


class ExecutionBarChart(QWidget):
    def __init__(self, color="#10B981"):
        super().__init__()
        self.data = []
        self.color = color
        self.setMinimumHeight(60)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

    def set_history(self, values):
        self.data = values
        self.update()

    def paintEvent(self, event):
        if not self.data: return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()

        # Sécurité pour éviter division par zéro
        try:
            val_pour_max = max(self.data)
            max_val = val_pour_max if val_pour_max > 0 else 1
        except:
            return

        # Paramètres des barres
        n_bars = len(self.data)
        gap = 2

        # CORRECTION : On utilise n_bars au lieu de max_bars qui n'existait pas
        bar_w = max(2, (w - (n_bars * gap)) / n_bars)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self.color))

        for i, val in enumerate(self.data):
            # Calcul de la hauteur (on garde 5px de marge en haut)
            bar_h = (val / max_val) * (h - 5)
            x = i * (bar_w + gap)
            y = h - bar_h

            # Dessin de la barre avec QRectF
            rect = QRectF(x, y, bar_w, bar_h)
            painter.drawRoundedRect(rect, 2, 2)  # Arrondi un peu plus visible (2px)