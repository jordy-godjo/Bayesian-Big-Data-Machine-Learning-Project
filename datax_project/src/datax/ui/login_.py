"""
DataX — Page de connexion
PyQt6 + QSS
"""

"""
192.168.1.18:1521/FREEPDB1
"""

"""
prompt : 
Donne-moi les 5 pires films (les moins bien notés) ayant strictement plus de 30000 votes
Donne moi les 10 films les mieux notés ayant plus de 50000 votes
"""

import sys
from pathlib import Path

# Ajoute la racine du projet au path (remonte de 3 niveaux : ui → datax → src → projet)
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QFrame, QSizePolicy, QMessageBox
)
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QRect
from PyQt6.QtGui import QFont, QColor, QPalette, QIcon
from src.datax.db.DatabaseModuleController import DatabaseModuleController

from src.datax.ui.admin_view import AdminView
from src.datax.ui.management_view import ManagementView
from src.datax.ui.user_view import UserView

# ─────────────────────────────────────────────
#  QSS — Feuille de style globale
# ─────────────────────────────────────────────
QSS = """
/* Fenêtre principale */
QWidget#MainWindow {
    background-color: #0A1628;
}

/* Carte de connexion */
QFrame#LoginCard {
    background-color: #132030;
    border: 1px solid #1E3448;
    border-radius: 16px;
}

/* Titre DataX */
QLabel#TitleLabel {
    color: #FFFFFF;
    font-size: 36px;
    font-weight: bold;
    font-family: 'Segoe UI', Arial;
}

/* Sous-titre */
QLabel#SubtitleLabel {
    color: #0EA5C9;
    font-size: 13px;
    font-family: 'Segoe UI', Arial;
    font-style: italic;
}

/* Labels des champs */
QLabel#FieldLabel {
    color: #94A3B8;
    font-size: 12px;
    font-family: 'Segoe UI', Arial;
    font-weight: bold;
}

/* Champs de saisie */
QLineEdit#InputField {
    background-color: #0D2137;
    color: #F0F9FF;
    border: 1px solid #1E3448;
    border-radius: 8px;
    padding: 10px 14px;
    font-size: 14px;
    font-family: 'Segoe UI', Arial;
    selection-background-color: #0891B2;
}

QLineEdit#InputField:focus {
    border: 1.5px solid #0891B2;
    background-color: #0A1E30;
}

QLineEdit#InputField:hover {
    border: 1px solid #0EA5C9;
}

/* Bouton de connexion */
QPushButton#LoginButton {
    background-color: #0891B2;
    color: #FFFFFF;
    border: none;
    border-radius: 8px;
    padding: 12px;
    font-size: 14px;
    font-weight: bold;
    font-family: 'Segoe UI', Arial;
}

QPushButton#LoginButton:hover {
    background-color: #0EA5C9;
}

QPushButton#LoginButton:pressed {
    background-color: #065A82;
}

QPushButton#LoginButton:disabled {
    background-color: #1E3448;
    color: #94A3B8;
}

/* Message d'erreur */
QLabel#ErrorLabel {
    color: #EF4444;
    font-size: 12px;
    font-family: 'Segoe UI', Arial;
}

/* Pied de page */
QLabel#FooterLabel {
    color: #3D566E;
    font-size: 11px;
    font-family: 'Segoe UI', Arial;
}

/* Barre de statut en bas */
QFrame#StatusBar {
    background-color: #0D2137;
    border-top: 1px solid #1E3448;
}

QLabel#StatusLabel {
    color: #0EA5C9;
    font-size: 11px;
    font-family: 'Segoe UI', Arial;
}
"""


# ─────────────────────────────────────────────
#  Fenêtre de connexion
# ─────────────────────────────────────────────
class LoginWindow(QWidget):

    def __init__(self):
        super().__init__()
        self.setObjectName("MainWindow")
        self.setWindowTitle("DataX — Connexion")
        self.setMinimumSize(900, 600)
        self.resize(1000, 650)
        self.setStyleSheet(QSS)
        self._build_ui()

    def _build_ui(self):
        # Layout principal (fond sombre)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Zone centrale (logo + carte)
        center = QHBoxLayout()
        center.setContentsMargins(0, 0, 0, 0)

        # ── Panneau gauche (branding) ──────────────
        left_panel = QVBoxLayout()
        left_panel.setContentsMargins(60, 60, 40, 40)
        left_panel.setSpacing(16)

        # Trait vertical coloré simulé par un label vide
        brand_row = QHBoxLayout()
        brand_row.setSpacing(16)

        accent_bar = QFrame()
        accent_bar.setFixedWidth(4)
        accent_bar.setStyleSheet("background-color: #0891B2; border-radius: 2px;")
        brand_row.addWidget(accent_bar)

        brand_texts = QVBoxLayout()
        brand_texts.setSpacing(4)

        title = QLabel("DataX")
        title.setObjectName("TitleLabel")
        brand_texts.addWidget(title)

        subtitle = QLabel("Optimisation intelligente de base de données")
        subtitle.setObjectName("SubtitleLabel")
        brand_texts.addWidget(subtitle)

        brand_row.addLayout(brand_texts)
        left_panel.addLayout(brand_row)

        left_panel.addSpacing(30)

        # Description
        desc = QLabel(
            "Connectez-vous pour accéder à votre espace\n"
            "selon votre rôle : Utilisateur, Management\n"
            "ou Administrateur."
        )
        desc.setStyleSheet("color: #4A7A9B; font-size: 13px; font-family: 'Segoe UI', Arial; line-height: 1.6;")
        desc.setWordWrap(True)
        left_panel.addWidget(desc)

        left_panel.addSpacing(30)

        # Indicateurs de rôles
        for role, color in [("Utilisateur", "#0891B2"), ("Management", "#F59E0B"), ("Administrateur", "#8B5CF6")]:
            role_row = QHBoxLayout()
            role_row.setSpacing(10)

            dot = QLabel("●")
            dot.setStyleSheet(f"color: {color}; font-size: 10px;")
            dot.setFixedWidth(16)
            role_row.addWidget(dot)

            role_label = QLabel(role)
            role_label.setStyleSheet("color: #94A3B8; font-size: 12px; font-family: 'Segoe UI', Arial;")
            role_row.addWidget(role_label)
            role_row.addStretch()

            left_panel.addLayout(role_row)

        left_panel.addStretch()

        # Version
        version = QLabel("v1.0 — L3N1 · Université Paris Cité")
        version.setObjectName("FooterLabel")
        left_panel.addWidget(version)

        # ── Panneau droit (formulaire) ─────────────
        right_panel = QVBoxLayout()
        right_panel.setContentsMargins(40, 60, 60, 40)
        right_panel.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        # Carte de connexion
        card = QFrame()
        card.setObjectName("LoginCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(36, 36, 36, 36)
        card_layout.setSpacing(16)

        # En-tête de la carte
        card_title = QLabel("Connexion")
        card_title.setStyleSheet("color: #FFFFFF; font-size: 22px; font-weight: bold; font-family: 'Segoe UI', Arial;")
        card_layout.addWidget(card_title)

        card_subtitle = QLabel("Entrez vos identifiants Oracle Database")
        card_subtitle.setStyleSheet("color: #4A7A9B; font-size: 12px; font-family: 'Segoe UI', Arial;")
        card_layout.addWidget(card_subtitle)

        card_layout.addSpacing(10)

        # Champ hôte / base
        host_label = QLabel("Hôte Oracle")
        host_label.setObjectName("FieldLabel")
        card_layout.addWidget(host_label)

        self.host_input = QLineEdit()
        self.host_input.setObjectName("InputField")
        self.host_input.setPlaceholderText("localhost:1521/XEPDB1")
        self.host_input.setText("localhost:1521/XEPDB1")
        self.host_input.setFixedHeight(42)
        card_layout.addWidget(self.host_input)

        # Champ utilisateur
        user_label = QLabel("Identifiant")
        user_label.setObjectName("FieldLabel")
        card_layout.addWidget(user_label)

        self.user_input = QLineEdit()
        self.user_input.setObjectName("InputField")
        self.user_input.setPlaceholderText("Votre identifiant Oracle")
        self.user_input.setFixedHeight(42)
        card_layout.addWidget(self.user_input)

        # Champ mot de passe
        pass_label = QLabel("Mot de passe")
        pass_label.setObjectName("FieldLabel")
        card_layout.addWidget(pass_label)

        self.pass_input = QLineEdit()
        self.pass_input.setObjectName("InputField")
        self.pass_input.setPlaceholderText("Votre mot de passe")
        self.pass_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pass_input.setFixedHeight(42)
        self.pass_input.returnPressed.connect(self._on_login)
        card_layout.addWidget(self.pass_input)

        # Message d'erreur (caché par défaut)
        self.error_label = QLabel("")
        self.error_label.setObjectName("ErrorLabel")
        self.error_label.setVisible(False)
        card_layout.addWidget(self.error_label)

        card_layout.addSpacing(8)

        # Bouton connexion
        self.login_btn = QPushButton("Se connecter")
        self.login_btn.setObjectName("LoginButton")
        self.login_btn.setFixedHeight(46)
        self.login_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.login_btn.clicked.connect(self._on_login)
        card_layout.addWidget(self.login_btn)

        right_panel.addWidget(card)

        # Assemblage gauche + droite
        center.addLayout(left_panel, stretch=45)
        center.addLayout(right_panel, stretch=55)

        root.addLayout(center, stretch=1)

        # ── Barre de statut ────────────────────────
        status_bar = QFrame()
        status_bar.setObjectName("StatusBar")
        status_bar.setFixedHeight(32)
        status_layout = QHBoxLayout(status_bar)
        status_layout.setContentsMargins(20, 0, 20, 0)

        status_dot = QLabel("●")
        status_dot.setStyleSheet("color: #10B981; font-size: 10px;")
        status_layout.addWidget(status_dot)

        status_text = QLabel("Oracle Database — En attente de connexion")
        status_text.setObjectName("StatusLabel")
        status_layout.addWidget(status_text)
        status_layout.addStretch()

        version_status = QLabel("DataX v1.0 · L3N1")
        version_status.setObjectName("FooterLabel")
        status_layout.addWidget(version_status)

        root.addWidget(status_bar)

    def show_login_page(self):
        """Méthode de rappel quand on se déconnecter pour réafficher le login."""
        self.show()
        self.pass_input.clear()
        self.login_btn.setEnabled(True)
        self.login_btn.setText("Se connecter")

    def _on_login(self):
        """Logique de connexion réelle à Oracle Database."""
        host_dsn = self.host_input.text().strip()
        user = self.user_input.text().strip()
        password = self.pass_input.text()

        if not user or not password:
            self._show_error("Veuillez remplir tous les champs.")
            return

        self._hide_error()
        self.login_btn.setEnabled(False)
        self.login_btn.setText("Authentification Oracle...")

        try:
            # Extraction des coordonnées du serveur depuis l'UI (champ Hôte)
            db_host, db_port, db_service = None, None, None
            if "/" in host_dsn:
                addr, db_service = host_dsn.split("/")
                if ":" in addr:
                    db_host, port_str = addr.split(":")
                    db_port = int(port_str)

            # --- Utilisation du nouveau fichier de chargement ---
            from src.datax.ui.components.loading import LoadingScreen
            loading_dialog = LoadingScreen(user, password, db_host, db_port, db_service, parent=self)
            loading_dialog.exec()
            
            auth_response = loading_dialog.auth_result
            
            if not auth_response:
                # Si la boîte de dialogue a été fermée anormalement
                self.login_btn.setEnabled(True)
                self.login_btn.setText("Se connecter")
                return
            # ----------------------------------------------------

            # 2. Vérification de la réponse du Contrôleur
            if auth_response.get("status") != "success":
                self._show_error(auth_response.get("message", "Erreur d'authentification inconnue."))
                self.login_btn.setEnabled(True)
                self.login_btn.setText("Se connecter")
                return
            
            # Succès de la connexion : on extrait l'objet encapsulé par le contrôleur
            # (nécessaire car les vues actuelles attendent un objet qui procède .get_role() et .schema)
            self.db_ctrl = auth_response.get('db_ctrl')
            self.db_conn = self.db_ctrl.db
            role = self.db_conn.get_role().lower() # On force en minuscule
            username = self.user_input.text().strip()
            
            # On ré-affiche l'écran de chargement qui s'était fermé, pour faire patienter pendant
            # la création de la fenêtre principale et le lancement de l'IA.
            loading_dialog.info_label.setText("Initialisation de l'espace de travail...\nVeuillez patienter.")
            loading_dialog.show()
            QApplication.processEvents()

            # Redirection des différentes rôles
            self.main_window = None

            if role == "role_admin":
                self.main_window = AdminView(username=username, db_conn=self.db_conn, on_logout=self.show_login_page)
                            
            elif role == "role_management":
                self.main_window = ManagementView(username=username, db_conn=self.db_conn, on_logout=self.show_login_page)
                            
            elif role == "role_utilisateur":
                self.main_window = UserView(username=username, accessible_tables=list(self.db_conn.schema.keys()), db_conn=self.db_conn, on_logout=self.show_login_page)
            
            else:
                loading_dialog.close()
                self._show_error(f"Rôle inconnu ({role}).")
                self.login_btn.setEnabled(True)
                return

            if self.main_window:
                loading_dialog.close()
                self.main_window.show()
                self.close()

        except Exception as e:
            if 'loading_dialog' in locals():
                loading_dialog.close()
            error_msg = str(e).split("]")[-1] if "]" in str(e) else str(e)
            self._show_error(f"Échec : {error_msg}")
            self.login_btn.setEnabled(True)
            self.login_btn.setText("Se connecter")

    def _show_error(self, msg: str):
        self.error_label.setText(f"⚠  {msg}")
        self.error_label.setVisible(True)

    def _hide_error(self):
        self.error_label.setVisible(False)


# ─────────────────────────────────────────────
#  Point d'entrée
# ─────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    window = LoginWindow()
    window.show()

    sys.exit(app.exec())
