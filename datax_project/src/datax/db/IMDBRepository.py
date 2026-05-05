class IMDBRepository:
    """
    Cette classe gère toute la logique liée aux données du cinéma.
    Elle transforme les questions de l'utilisateur en requêtes SQL précises.
    """

    def __init__(self, db_connection):
        # On utilise l'objet DatabaseConnection
        self.db = db_connection
        # On récupère le nom du schéma pour être sûr de ne pas se tromper
        self.schema_prefix = "ADMIN_DATAX"

    def find_movies_by_year(self, year: int, limit: int = 20):
        """
        Recherche les titres de films pour une année spécifique.
        """
        # Sécurité : on s'assure que year est bien un nombre pour éviter les injections SQL
        if not isinstance(year, int):
            raise ValueError("L'année doit être un nombre entier.")

        # On construit la requête en respectant leur besoin du préfixe ADMIN_DATAX
        sql = f"""
            SELECT primaryTitle, startYear, genres 
            FROM {self.schema_prefix}.TITLE_BASICS 
            WHERE startYear = {year} 
            AND titleType = 'movie'
            ORDER BY primaryTitle
            FETCH FIRST {limit} ROWS ONLY
        """
        # On appelle leur méthode execute() qui renvoie une liste de dictionnaires
        return self.db.execute(sql)

    def get_movie_details(self, tconst: str):
        """
        Récupère toutes les infos d'un film (avec sa note) via une jointure.
        """
        sql = f"""
            SELECT t.primaryTitle, t.startYear, r.averageRating, r.numVotes
            FROM {self.schema_prefix}.TITLE_BASICS t
            JOIN {self.schema_prefix}.TITLE_RATINGS r ON t.tconst = r.tconst
            WHERE t.tconst = '{tconst}'
        """
        return self.db.execute(sql)

    def get_available_tables(self):
        """
        Utiliser DatabaseConnection pour lister les tables.
        """
        return list(self.db.schema.keys())