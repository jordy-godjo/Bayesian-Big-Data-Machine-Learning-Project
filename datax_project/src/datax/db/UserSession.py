class UserSession:
    """ Représente la session active d'un utilisateur connecté. """
    def __init__(self, user_id: int, username: str, role: str):
        self.__user_id = user_id
        self.__username = username
        self.__role = role

    def is_admin(self) -> bool:
        """Vérifie si l'utilisateur possède le rôle administrateur."""
        return self.__role.lower() == "role_admin"

    def get_user_role(self) -> str:
        """Retourne le rôle actuel de l'utilisateur."""
        return self.__role

    def to_dict(self):
        """Formate les attributs de la session pour la vue (UI)."""
        d_role = "Utilisateur"
        if self.is_admin(): d_role = "Administrateur"
        elif self.__role == "ROLE_MANAGEMENT": d_role = "Management"
        
        tables = "Toutes" if d_role == "Administrateur" else ("Toutes (lecture)" if d_role == "Management" else "Droits standards")
        
        # Statut est déterminé via une propriété à la volée ou mis par défaut
        status = getattr(self, "_status", "Actif")
        
        return {
            "login": self.__username,
            "role": d_role,
            "tables": tables,
            "status": status
        }

    @staticmethod
    def fetch_all_users(db_connection):
        """
        Va chercher la liste de tous nos utilisateurs directement dans la base de données Oracle.
        (On utilise @staticmethod car on a besoin de cette liste AVANT d'avoir créé un utilisateur spécifique)
        """
        sql = "SELECT u.USER_ID, u.USERNAME, r.GRANTED_ROLE, u.ACCOUNT_STATUS FROM DBA_USERS u JOIN DBA_ROLE_PRIVS r ON u.USERNAME = r.GRANTEE WHERE r.GRANTED_ROLE IN ('ROLE_ADMIN', 'ROLE_MANAGEMENT', 'ROLE_UTILISATEUR') ORDER BY r.GRANTED_ROLE, u.USERNAME"
        try:
            raw_data = db_connection.execute(sql)
            users_list = []
            
            if not isinstance(raw_data, list):
                if hasattr(raw_data, 'get') and "results" in raw_data:
                    raw_data = raw_data["results"]
                else:
                    return []

            for row in raw_data:
                user_id = row.get("USER_ID", 0)
                username = row.get("USERNAME", "").lower()
                raw_role = row.get("GRANTED_ROLE", "")
                status = "Actif" if "OPEN" in str(row.get("ACCOUNT_STATUS", "")) else "Inactif"
                
                # L'objet s'instancie lui-même
                session_obj = UserSession(user_id=user_id, username=username, role=raw_role)
                session_obj._status = status  # Injection du statut temporaire
                
                users_list.append(session_obj.to_dict())
                
            return users_list
        except Exception as e:
            print(f"Erreur UserSession.fetch_all_users: {e}")
            return []

    @staticmethod
    def create_user(db_connection, username, password, raw_role):
        """
        Crée formellement un nouvel utilisateur Oracle et lui attribue son rôle d'application.
        Gère les contraintes liées au tablespace pour assurer que l'utilisateur peut interagir si besoin.
        """
        try:
            # Sécurité anti-injection basique (noms de role simples, username alphanum)
            if not username.replace("_", "").isalnum():
                return False, "Le nom d'utilisateur doit être alphanumérique."
                
            # 1. Création du compte
            sql_create = f"CREATE USER {username} IDENTIFIED BY \"{password}\" DEFAULT TABLESPACE users QUOTA UNLIMITED ON users"
            db_connection.execute_crud(sql_create)
            
            # 2. Permissions basiques de connexion
            db_connection.execute_crud(f"GRANT CREATE SESSION TO {username}")
            
            # 3. Attribution du rôle
            if raw_role in ["role_admin", "role_management", "role_utilisateur"]:
                db_connection.execute_crud(f"GRANT {raw_role} TO {username}")
                
            return True, f"L'utilisateur {username} a été créé avec succès."
        except Exception as e:
            err_str = str(e).lower()
            if "ora-01920" in err_str: return False, f"L'utilisateur {username} existe déjà dans Oracle."
            return False, f"Erreur de création: {e}"

    @staticmethod
    def delete_user(db_connection, username):
        """Supprime physiquement l'utilisateur de la base de données Oracle."""
        try:
            if not username.replace("_", "").isalnum():
                return False, "Nom d'utilisateur invalide."
            if username.lower() == "admin_datax" or username.lower() == "sys":
                return False, "La suppression des comptes systèmes ou de l'administrateur racine est protégée."
                
            sql_drop = f"DROP USER {username} CASCADE"
            db_connection.execute_crud(sql_drop)
            return True, "Utilisateur supprimé d'Oracle."
        except Exception as e:
            return False, str(e)