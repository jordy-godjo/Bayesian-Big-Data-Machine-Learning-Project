from .QueryInspector import QueryInspector
from .PerformanceMonitor import PerformanceMonitor
from .ResultFormatter import ResultFormatter
from .AccessControlManager import AccessControlManager
from .IMDBRepository import IMDBRepository
from .UserSession import UserSession


class DatabaseModuleController:
    """Le cerveau qui coordonne la sécurité, la performance et la connexion."""

    def __init__(self, db_connection=None):  # Mis à None par défaut
        self.db = db_connection
        self.inspector = QueryInspector()
        self.perf_monitor = PerformanceMonitor()
        self.formatter = ResultFormatter()
        self.acl = AccessControlManager()  # Initialisation ACL
        self.repository = None

        if db_connection:
            self.repository = IMDBRepository(self.db)


    def authenticate(self, user, password, host=None, port=None, service_name=None):
        """
        Gère l'entrée dans l'application en utilisant les filtres du module base de données.
        C'est cette méthode que l'UI appellera.
        """
        # 1. On vérifie la charge AVANT de tenter quoi que ce soit
        if self.perf_monitor.is_database_overloaded():
            return {"status": "error", "message": "Base Oracle surchargée. Connexion refusée par sécurité."}

        try:
            # 2. On appelle la classe de connexion
            from .DatabaseConnection import DatabaseConnection
            
            # Prise en charge des variables d'hôte personnalisées envoyées par l'UI
            if host:
                DatabaseConnection.HOST = host
            if port:
                DatabaseConnection.PORT = port
            if service_name:
                DatabaseConnection.SERVICE_NAME = service_name
                
            self.db = DatabaseConnection(user, password)

            # 3. On prépare le repository avec la nouvelle connexion
            self.repository = IMDBRepository(self.db)

            return {"status": "success"}
        except Exception as e:
            return {"status": "error", "message": f"Échec d'authentification : {str(e)}"}

    # ─────────────────────────────────────────────────────────────────────────

    def process_query(self, sql_query):
        """ Exécute une requête SQL avec tes filtres de sécurité. """

        # ÉTAPE 1 : QueryInspector (Sécurité syntaxique)
        if not self.inspector.is_valid(sql_query):
            return {"status": "error", "message": "Sécurité : Requête rejetée par l'inspecteur."}

        # ÉTAPE 2 : PerformanceMonitor (Santé du serveur)
        if self.perf_monitor.is_database_overloaded():
            return {"status": "error", "message": "Base de données surchargée."}

        # ÉTAPE 3 : Exécution
        try:
            verb = sql_query.strip().split()[0].upper()
            if verb == "SELECT":
                raw_data = self.db.execute(sql_query)
                return {"status": "success", "data": self.formatter.format_to_json(raw_data)}
            else:
                self.db.execute_crud(sql_query)
                return {"status": "success", "message": "Opération effectuée avec succès."}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ─────────────────────────────────────────────────────────────────────────

    def get_all_users(self):
        """
        Récupération des utilisateurs via UserSession. (session qui sont enregistré sur Oracle)
        """
        return UserSession.fetch_all_users(self.db)

    def create_user(self, username, password, display_role):
        """
        Délègue la création de l'utilisateur au modèle UserSession.
        Convertit le rôle UI vers le rôle Oracle applicatif.
        """
        raw_role = "role_utilisateur"
        if display_role == "Administrateur": raw_role = "role_admin"
        elif display_role == "Management": raw_role = "role_management"
        
        return UserSession.create_user(self.db, username, password, raw_role)

    def delete_user(self, username):
        """
        Délègue la suppression de l'utilisateur.
        """
        return UserSession.delete_user(self.db, username)