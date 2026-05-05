"""
DataX — Composant Topbar
Barre supérieure commune à toutes les vues.
"""

from PyQt6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QLabel


class Topbar(QFrame):
    """
    Barre supérieure DataX réutilisable.

    Paramètres :
        subtitle      : texte sous « DataX » (ex: "Console Administrateur")
        username       : nom affiché dans le badge
        accent_color   : couleur du trait vertical et du sous-titre
        badge_color    : couleur de fond du badge utilisateur
        indicators     : liste de tuples (texte, couleur) pour les indicateurs de statut
    """

    def __init__(self, subtitle, username, accent_color="#0891B2",
                 badge_color="#0891B2", indicators=None):
        super().__init__()
        self.setObjectName("Topbar")
        self.setFixedHeight(52)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(12)

        # Trait coloré vertical
        accent = QFrame()
        accent.setFixedSize(4, 28)
        accent.setStyleSheet(f"background-color: {accent_color}; border-radius: 2px;")
        layout.addWidget(accent)

        # Titres
        titles = QVBoxLayout()
        titles.setSpacing(0)

        title = QLabel("DataX")
        title.setObjectName("AppTitle")
        titles.addWidget(title)

        sub = QLabel(subtitle)
        sub.setObjectName("AppSub")
        sub.setStyleSheet(f"color: {accent_color}; font-size: 11px; font-style: italic;")
        titles.addWidget(sub)

        layout.addLayout(titles)
        layout.addStretch()

        # Indicateurs de statut (optionnel)
        if indicators:
            for text, color in indicators:
                lbl = QLabel(text)
                lbl.setStyleSheet(f"color: {color}; font-size: 12px;")
                layout.addWidget(lbl)

                sep = QLabel("|")
                sep.setStyleSheet("color: #1E3448;")
                layout.addWidget(sep)

        # Badge utilisateur
        badge = QLabel(username)
        badge.setStyleSheet(
            f"background-color: transparent; " 
            f"color: {badge_color}; "
            f"font-size: 13px; "
            f"font-weight: bold; "
            f"border: none; "
            f"padding: 0px 8px;"
        )
        layout.addWidget(badge)
