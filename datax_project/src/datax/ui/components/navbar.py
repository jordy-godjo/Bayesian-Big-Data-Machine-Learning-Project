"""
DataX — Composant Navbar
Menu de navigation latéral gauche, réutilisable par toutes les vues.
"""

from PyQt6.QtWidgets import QFrame, QVBoxLayout, QLabel, QPushButton
from PyQt6.QtCore import Qt, pyqtSignal


class Navbar(QFrame):
    """
    Menu latéral gauche avec boutons de navigation et bouton déconnexion.

    Signaux :
        section_changed(int) : émis quand on clique sur un bouton de navigation
        logout_requested()   : émis quand on clique sur « Déconnexion »

    Paramètres :
        items        : liste de tuples (label, index) ex: [("📊  Dashboard", 0), ...]
        width        : largeur fixe du panneau (défaut 220px)
        accent_color : couleur du trait actif à gauche du bouton sélectionné
    """

    section_changed = pyqtSignal(int)
    logout_requested = pyqtSignal()

    def __init__(self, items, width=220, accent_color="#0891B2"):
        super().__init__()
        self.setObjectName("Navbar")
        self.setFixedWidth(width)
        self.accent_color = accent_color
        self.nav_btns = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 20, 12, 20)
        layout.setSpacing(4)

        title = QLabel("NAVIGATION")
        title.setObjectName("NavTitle")
        layout.addWidget(title)
        layout.addSpacing(8)

        # Boutons de navigation
        for label, idx in items:
            btn = QPushButton(label)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, i=idx: self._on_click(i))
            layout.addWidget(btn)
            self.nav_btns.append(btn)

        # Sélectionner le premier par défaut
        self.set_active(0)

        layout.addStretch()

        # Bouton déconnexion
        logout = QPushButton("⬡  Déconnexion")
        logout.setStyleSheet(
            "QPushButton { background: transparent; color: #4A7A9B; "
            "border: 1px solid #1E3448; border-radius: 8px; padding: 8px; font-size: 12px; }"
            "QPushButton:hover { color: #EF4444; border-color: #EF4444; }"
        )
        logout.clicked.connect(self.logout_requested.emit)
        layout.addWidget(logout)

    def _on_click(self, idx: int):
        """Appelé quand un bouton de navigation est cliqué."""
        self.set_active(idx)
        self.section_changed.emit(idx)

    def set_active(self, idx: int):
        """Met en surbrillance le bouton à l'index donné."""
        for i, btn in enumerate(self.nav_btns):
            if i == idx:
                btn.setStyleSheet(
                    f"background-color: #1E3448; color: #FFFFFF; "
                    f"border: none; border-left: 3px solid {self.accent_color}; "
                    f"border-radius: 0px; text-align: left; padding: 10px 14px; "
                    f"font-size: 13px; font-weight: bold;"
                )
            else:
                btn.setStyleSheet(
                    "background-color: transparent; color: #94A3B8; "
                    "border: none; border-radius: 8px; text-align: left; "
                    "padding: 10px 14px; font-size: 13px;"
                )
