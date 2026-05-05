from PyQt6.QtWidgets import QWidget, QSizePolicy
from PyQt6.QtGui import QPainter, QPen, QColor, QPainterPath, QLinearGradient, QFont
from PyQt6.QtCore import Qt, QPointF


class Sparkline(QWidget):
    def __init__(self, color="#0EA5C9", parent=None):
        super().__init__(parent)
        self.data = []
        self.color = color
        self.setMinimumHeight(130)  # Un peu plus haut pour les indicateurs
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

    def set_history(self, values):

        self.data = values
        self.update()

    def paintEvent(self, event):
        if not self.data or len(self.data) < 3: return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        max_val = max(self.data) if max(self.data) > 0 else 1

        # Marges pour les textes (Indicateurs)
        margin_top, margin_bottom, margin_side = 20, 25, 10
        draw_h = h - margin_top - margin_bottom
        draw_w = w - (margin_side * 2)

        # --- 1. GRILLE ET INDICATEURS ---
        painter.setFont(QFont('Segoe UI', 7))
        painter.setPen(QPen(QColor("#3D566E"), 1, Qt.PenStyle.DashLine))

        # Ligne de milieu et Max
        mid_y = margin_top + (draw_h / 2)
        painter.drawLine(margin_side, int(mid_y), w - margin_side, int(mid_y))

        painter.setPen(QColor("#4A7A9B"))
        painter.drawText(margin_side, margin_top - 5, f"MAX: {max_val}")
        painter.drawText(margin_side, h - 5, "Il y a 24h")
        painter.drawText(w - 50, h - 5, "Maintenant")

        # --- 2. CALCUL DU CHEMIN SMOOTH (Bézier) ---
        points = []
        for i, val in enumerate(self.data):
            x = margin_side + (i / (len(self.data) - 1)) * draw_w
            y = (draw_h + margin_top) - (val / max_val) * draw_h
            points.append(QPointF(x, y))

        path = QPainterPath()
        path.moveTo(points[0])

        for i in range(len(points) - 1):
            p1 = points[i]
            p2 = points[i + 1]
            # Points de contrôle pour le lissage
            ctrl1 = QPointF(p1.x() + (p2.x() - p1.x()) / 2, p1.y())
            ctrl2 = QPointF(p1.x() + (p2.x() - p1.x()) / 2, p2.y())
            path.cubicTo(ctrl1, ctrl2, p2)

        # --- 3. DESSIN DU REMPLISSAGE ---
        fill_path = QPainterPath(path)
        fill_path.lineTo(points[-1].x(), h - margin_bottom)
        fill_path.lineTo(points[0].x(), h - margin_bottom)
        fill_path.closeSubpath()

        grad = QLinearGradient(0, margin_top, 0, h - margin_bottom)
        c = QColor(self.color)
        grad.setColorAt(0, QColor(c.red(), c.green(), c.blue(), 100))
        grad.setColorAt(1, QColor(c.red(), c.green(), c.blue(), 0))
        painter.fillPath(fill_path, grad)

        # --- 4. DESSIN DE LA LIGNE ---
        pen = QPen(QColor(self.color), 2)
        painter.setPen(pen)
        painter.drawPath(path)