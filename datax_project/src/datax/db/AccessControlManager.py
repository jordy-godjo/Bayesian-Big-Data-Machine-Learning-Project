class AccessControlManager:
    """
    Gère les droits d'accès applicatifs aux tables du dataset IMDB.
    """

    def __init__(self):
        # On utilise les noms exacts des rôles détectés par leur DatabaseConnection
        self.__roles_permissions = {
            "role_admin": ["TITLE_BASICS", "TITLE_RATINGS", "NAME_BASICS", "USERS"],
            "role_utilisateur": ["TITLE_BASICS", "TITLE_RATINGS"],
            "role_management": ["TITLE_BASICS", "NAME_BASICS"]
        }

    def check_user_privileges(self, user_role: str, table: str) -> bool:
        """
        Vérifie si un rôle a le droit d'accéder à une table.
        """
        if not user_role or not table:
            return False

        # On récupère la liste pour le rôle (en minuscule pour matcher les clés)
        allowed_tables = self.__roles_permissions.get(user_role.lower(), [])

        # IMPORTANT : On met la table en MAJUSCULE pour comparer avec la liste
        return table.upper() in allowed_tables