import sys
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QProgressBar
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from src.datax.db.DatabaseModuleController import DatabaseModuleController

class AuthWorker(QThread):
    """
    Worker pour exécuter l'authentification Oracle en arrière-plan sans bloquer l'UI.
    """
    finished = pyqtSignal(dict)
    progress = pyqtSignal(str)
    
    def __init__(self, user, password, host, port, service_name):
        super().__init__()
        self.user = user
        self.password = password
        self.host = host
        self.port = port
        self.service_name = service_name
        
    def run(self):
        try:
            self.progress.emit("Authentification Oracle en cours...\nVeuillez patienter.")
            db_ctrl = DatabaseModuleController()
            auth_response = db_ctrl.authenticate(
                user=self.user, 
                password=self.password,
                host=self.host,
                port=self.port,
                service_name=self.service_name
            )
            
            # Préchauffage du modèle IA dans ce même thread d'arrière-plan
            # Cela permet de bloquer ici au lieu de figer l'UI principale par la suite
            if auth_response.get("status") == "success":
                self.progress.emit("Chargement du modèle IA.")
                # L'UI (loading.py) communique UNIQUEMENT avec AIModuleController
                from src.datax.ai.AIModuleController import AIModuleController
                ai_ctrl = AIModuleController(db=db_ctrl.db, ollama_model="llama3.1:8b")
                auth_response['ai_ctrl'] = ai_ctrl
                
            # Ajout du contrôleur au dictionnaire de réponse pour pouvoir l'extraire après
            auth_response['db_ctrl'] = db_ctrl
            self.finished.emit(auth_response)
        except Exception as e:
            self.finished.emit({"status": "error", "message": str(e)})


class LoadingScreen(QDialog):
    """
    Boîte de dialogue modale affichant une animation de chargement
    pendant que l'authentification s'effectue en arrière-plan.
    """
    def __init__(self, user, password, host, port, service_name, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Connexion")
        self.setFixedSize(380, 140)
        
        # Supprime la bordure de fenêtre standard pour un style plus moderne "popup"
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setModal(True)
        
        # Style (reprend les codes couleurs de DataX)
        self.setStyleSheet("""
            QDialog {
                background-color: #132030;
                border: 1px solid #1E3448;
                border-radius: 12px;
            }
            QLabel {
                color: #FFFFFF;
                font-family: 'Segoe UI', Arial;
                font-size: 14px;
            }
            QProgressBar {
                border: none;
                background-color: #0D2137;
                border-radius: 4px;
                height: 6px;
            }
            QProgressBar::chunk {
                background-color: #0EA5C9;
                border-radius: 4px;
            }
        """)

        # Layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(20)

        # Texte d'information
        self.info_label = QLabel("Authentification Oracle en cours...\nVeuillez patienter.")
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.info_label)

        # Barre de progression infinie
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0) # Mode indéterminé
        self.progress_bar.setTextVisible(False)
        layout.addWidget(self.progress_bar)
        
        self.auth_result = None

        # Lancement du Thread contenant l'opération bloquante
        self.worker = AuthWorker(user, password, host, port, service_name)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished.connect(self._on_finished)
        self.worker.start()

    def _on_progress(self, msg):
        self.info_label.setText(msg)

    def _on_finished(self, result):
        """Appelé quand le worker a terminé l'opération."""
        self.auth_result = result
        self.accept() # Ferme la boîte de dialogue
