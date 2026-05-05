"""
DataX — Point d'entrée principal
Lance la fenêtre de connexion.
"""

import sys
from pathlib import Path

# Ajoute la racine du projet au path (remonte de 3 niveaux : ui → datax → src → projet)
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from PyQt6.QtWidgets import QApplication
from login_ import LoginWindow


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    window = LoginWindow()
    window.show()

    sys.exit(app.exec())