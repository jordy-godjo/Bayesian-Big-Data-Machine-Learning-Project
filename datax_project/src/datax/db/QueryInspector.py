class QueryInspector:
    """ Analyse les requêtes SQL pour garantir la sécurité et la validité avant exécution."""
    def __init__(self, max_length: int = 500):
        # Liste de mots-clés interdits pour éviter les bêtises (DROP, DELETE, etc.)
        self.__forbidden_keywords = ["drop", "delete", "truncate", "update"]
        self.__max_length = max_length

    def is_valid(self, sql_query: str) -> bool:
        """
        Vérifie si la requête est conforme aux règles de base.
        """
        # Règle 1 : La longueur
        if not sql_query or not sql_query.strip():
            return False
        if len(sql_query) > self.__max_length:
            print("Erreur : Requête trop longue.")
            return False

        # Règle 2 : Absence de patterns malveillants
        if self.__detect_malicious_patterns(sql_query):
            print("Erreur : Pattern malveillant détecté !")
            return False

        return True

    def __detect_malicious_patterns(self, sql_query: str) -> bool:
        """
        Méthode privée qui cherche les mots interdits dans une requete SQL.
        """
        query_lower = sql_query.lower()
        for keyword in self.__forbidden_keywords:
            if keyword in query_lower:
                return True
        return False