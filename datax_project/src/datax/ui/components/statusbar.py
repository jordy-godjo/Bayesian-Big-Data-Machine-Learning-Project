"""
DataX — Composant StatusBar
Barre de statut en bas de la fenêtre.
"""

from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel


class AppStatusBar(QFrame):
    """
    Barre de statut affichée en bas de chaque vue.

    Paramètres :
        initial_text : texte affiché à gauche au démarrage
        right_text   : texte affiché à droite (version, etc.)
    """

    def __init__(self, initial_text="Prêt",
                 right_text="DataX v1.0 · L3N1 · Université Paris Cité"):
        super().__init__()
        self.setObjectName("StatusBar")
        self.setFixedHeight(24)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)

        self.text_label = QLabel(initial_text)
        self.text_label.setObjectName("StatusTxt")
        layout.addWidget(self.text_label)

        layout.addStretch()

        right = QLabel(right_text)
        right.setObjectName("StatusTxt")
        layout.addWidget(right)

    def set_text(self, text: str):
        """Met à jour le texte de la barre de statut."""
        self.text_label.setText(text)
