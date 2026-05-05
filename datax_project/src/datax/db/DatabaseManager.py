import oracledb

class DatabaseManager:
    """ Gère le cycle de vie de la connexion à la base de données Oracle."""
    def __init__(self, user, password, host=None, port=None, service_name=None, dsn=None):
        self._user = user
        self._password = password
        if dsn :
            self._dsn = dsn
        else:
            self._dsn =f"{host}:{port}/{service_name}"

        self._connection = None

    def open_connection(self):
        """ Opens a connection to the database """

        try:
            self._connection = oracledb.connect(
                user=self._user,
                password=self._password,
                dsn=self._dsn
            )
            print(" Connecté au conteneur")
        except Exception as e:
            print(f" Échec de connexion : {e}")

    def execute_sql(self, sql_query: str):
        """ Exécute une requête SQL """
        if not self._connection:
            print(" Erreur : Aucune connexion ouverte.")
            return None

        try:
            with self._connection.cursor() as cursor:
                cursor.execute(sql_query)
                return cursor.fetchall()
        except Exception as e:
            print(f"Erreur lors de l'exécution SQL : {e}")
            return None

    def close_connection(self):
        """ Ferme la connexion """
        if self._connection:
            self._connection.close()
            self._connection = None
            print("Connexion fermée.")