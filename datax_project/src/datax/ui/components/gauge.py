from PyQt6.QtWidgets import QProgressBar
from PyQt6.QtCore import Qt


class DashGauge(QProgressBar):
    """
    Jauge de performance réutilisable avec changement de couleur dynamique.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(8)  # Fine et élégante
        self.setTextVisible(False)
        self.setRange(0, 100)
        self.apply_style("#2ecc71")  # Vert par défaut

    def apply_style(self, color):
        self.setStyleSheet(f"""
            QProgressBar {{
                border: none;
                background-color: #1E3448; /* Couleur sombre cohérente avec le séparateur */
                border-radius: 4px;
            }}
            QProgressBar::chunk {{
                background-color: {color};
                border-radius: 4px;
            }}
        """)

    def update_status(self, current_val, max_val=1000):
        """Met à jour la valeur et la couleur selon le pourcentage."""
        self.setMaximum(max_val)
        self.setValue(int(min(current_val, max_val)))

        percent = (current_val / max_val) * 100
        if percent < 40:
            self.apply_style("#10B981")  # Green (Emerald)
        elif percent < 75:
            self.apply_style("#F59E0B")  # Amber
        else:
            self.apply_style("#EF4444")  # Red