#!/usr/bin/env python3

"""

DatabaseConnection.py — Connexion Oracle centralisée pour DataX L3N1.

Caractéristiques :

  - oracledb thin mode (aucun client Oracle requis sur le poste client)

  - Base distante : Oracle AI Database 23.26.1, service FREEPDB1

  - Détection automatique du rôle via SESSION_ROLES

  - Schéma limité au schéma admin_dataX (ALL_TAB_COLUMNS / ALL_TAB_PRIVS)

  - Vérification des droits DML avant execute_crud()

  - Prompt Ollama généré dynamiquement (get_schema_prompt)

Compatibilité PyQt6 :

  Les méthodes execute() et execute_crud() sont bloquantes (I/O réseau).

  Ne pas les appeler depuis le thread principal Qt.

  Pattern recommandé — créer une instance par QThread :

      class WorkerThread(QThread):

          result = pyqtSignal(list)

          def __init__(self, user, pwd, sql):

              super().__init__()

              self.user, self.pwd, self.sql = user, pwd, sql

          def run(self):

              with DatabaseConnection(self.user, self.pwd) as db:

                  self.result.emit(db.execute(self.sql))

  Les connexions oracledb ne sont PAS partageables entre threads.

Usage rapide :

    with DatabaseConnection(username="admin_dataX", password="L3N1") as db:

        print(db.get_role())

        rows = db.execute(

            "SELECT primary_title FROM admin_dataX.title_basics "

            "FETCH FIRST 5 ROWS ONLY"

        )

        db.execute_crud(

            "INSERT INTO admin_dataX.title_ratings VALUES (:tconst, :avg, :votes)",

            params={"tconst": "tt9999999", "avg": 8.5, "votes": 1000}

        )

"""

import oracledb

class DatabaseConnection:

    """

    Connexion Oracle centralisée pour le projet DataX (L3N1).

    Constantes de classe :

        HOST, PORT, SERVICE_NAME — coordonnées du serveur Oracle distant.

    Attributs d'instance :

        username    (str)  : nom d'utilisateur Oracle

        role        (str)  : rôle détecté ('role_admin' | 'role_management' | 'role_utilisateur')

        schema      (dict) : table_name → {"columns": [{"name", "type", "nullable"}, …]}

        _privileges (dict) : table_name → set de privilèges accordés

    """

    # ── Constantes de connexion (à renseigner avant déploiement) ─────────────

    HOST         = "localhost"

    PORT         = 1521

    SERVICE_NAME = "FREEPDB1"

    # ── Rôles Oracle reconnus (valeurs SESSION_ROLES retournées en majuscules) ─

    _KNOWN_ROLES = ("ROLE_ADMIN", "ROLE_MANAGEMENT", "ROLE_UTILISATEUR")

    # ── Tables accessibles exclusivement par role_management ─────────────────

    _MANAGEMENT_TABLES = frozenset({"TITLE_BASICS", "TITLE_RATINGS", "NAME_BASICS"})

    # ── Opérations DML autorisées par rôle ────────────────────────────────────

    _ROLE_DML = {

        "role_admin":       frozenset({"INSERT", "UPDATE", "DELETE", "CREATE", "GRANT", "DROP"}),

        "role_management":  frozenset(),

        "role_utilisateur": frozenset(),

    }

    # ─────────────────────────────────────────────────────────────────────────

    #  Constructeur

    # ─────────────────────────────────────────────────────────────────────────

    def __init__(self, username: str, password: str):

        """

        Établit la connexion Oracle et introspect le schéma admin_dataX.

        Args:

            username : Nom d'utilisateur Oracle.

            password : Mot de passe Oracle.

        """

        self.username    = username

        self.schema      : dict = {}   # table_name → {"columns": [...]}

        self._privileges : dict = {}   # table_name → set de privilèges accordés

        self.role        : str  = ""

        dsn = f"{self.HOST}:{self.PORT}/{self.SERVICE_NAME}"

        self._conn = oracledb.connect(user=username, password=password, dsn=dsn)

        self.role = self._fetch_role()

        self._fetch_schema()

    # ─────────────────────────────────────────────────────────────────────────

    #  Détection du rôle Oracle

    # ─────────────────────────────────────────────────────────────────────────

    def _fetch_role(self) -> str:

        """Interroge SESSION_ROLES et retourne le premier rôle DataX reconnu."""

        with self._conn.cursor() as cur:

            cur.execute("SELECT role FROM session_roles")

            session_roles = {row[0].upper() for row in cur.fetchall()}

        for r in self._KNOWN_ROLES:

            if r in session_roles:

                return r.lower()          # ex. "role_admin"

        return "role_utilisateur"         # fallback minimal

    # ─────────────────────────────────────────────────────────────────────────

    #  Introspection du schéma admin_dataX

    # ─────────────────────────────────────────────────────────────────────────

    def _fetch_schema(self):

        """Charge colonnes et privilèges pour toutes les tables admin_dataX visibles."""

        with self._conn.cursor() as cur:

            # 1. Tables du schéma admin_dataX accessibles par cet utilisateur

            cur.execute("""

                SELECT DISTINCT table_name

                FROM   all_tab_columns

                WHERE  owner = 'ADMIN_DATAX'

                ORDER  BY table_name

            """)

            tables = [row[0] for row in cur.fetchall()]

            # 2. Colonnes + types Oracle de chaque table

            for table in tables:

                cur.execute("""

                    SELECT column_name, data_type,

                           data_length, data_precision, data_scale, nullable

                    FROM   all_tab_columns

                    WHERE  owner = 'ADMIN_DATAX'

                      AND  table_name = :tn

                    ORDER  BY column_id

                """, {"tn": table})

                columns = []

                for col_name, data_type, length, precision, scale, nullable in cur.fetchall():

                    if data_type == "NUMBER" and precision is not None:

                        type_str = f"NUMBER({precision},{scale or 0})"

                    elif data_type == "VARCHAR2":

                        type_str = f"VARCHAR2({length})"

                    else:

                        type_str = data_type

                    columns.append({

                        "name"    : col_name,

                        "type"    : type_str,

                        "nullable": nullable == "Y",

                    })

                self.schema[table] = {"columns": columns}

            # 3. Privilèges accordés à cet utilisateur sur le schéma admin_dataX

            cur.execute("""

                SELECT table_name, privilege

                FROM   all_tab_privs

                WHERE  table_schema = 'ADMIN_DATAX'

                  AND  grantee      = :grantee

            """, {"grantee": self.username.upper()})

            for table, priv in cur.fetchall():

                self._privileges.setdefault(table, set()).add(priv)

        # L'utilisateur admin_dataX est propriétaire : droits complets implicites

        if self.username.upper() == "ADMIN_DATAX":

            for table in self.schema:

                self._privileges[table] = {"SELECT", "INSERT", "UPDATE", "DELETE"}

    # ─────────────────────────────────────────────────────────────────────────

    #  Exécution de requêtes

    # ─────────────────────────────────────────────────────────────────────────

    def execute(self, sql: str) -> list:

        """

        Exécute une requête SQL (SELECT) et retourne les résultats.

        Retourne une liste de dictionnaires {nom_colonne: valeur}.

        Méthode bloquante — appeler depuis un QThread, jamais depuis le thread Qt principal.

        Args:

            sql : Requête SQL Oracle à exécuter.

        Returns:

            Liste de dicts, un dict par ligne de résultat.

        """

        with self._conn.cursor() as cur:

            cur.execute(sql)

            cols = [d[0] for d in cur.description] if cur.description else []

            return [dict(zip(cols, row)) for row in cur.fetchall()]

    def execute_stream(self, sql: str, batch_size: int = 50):

        """

        Exécute une requête SELECT et génère les résultats par lots (streaming).

        Permet d'afficher les premières lignes sans attendre la fin du fetch complet,

        utile pour les requêtes longues sur de grosses tables.

        Args:

            sql        : Requête SQL Oracle.

            batch_size : Nombre de lignes par lot yielded.

        Yields:

            Liste de dicts (batch_size lignes max par itération).

        """

        with self._conn.cursor() as cur:

            cur.execute(sql)

            cols = [d[0] for d in cur.description] if cur.description else []

            while True:

                raw = cur.fetchmany(batch_size)

                if not raw:

                    break

                yield [dict(zip(cols, row)) for row in raw]

    def execute_crud(self, sql: str, params: dict = None) -> bool:

        """

        Exécute un INSERT / UPDATE / DELETE après vérification des droits du rôle.

        Méthode bloquante — appeler depuis un QThread, jamais depuis le thread Qt principal.

        Args:

            sql    : Requête DML Oracle.

            params : Variables bind Oracle (dict ou None).

        Returns:

            True si l'opération a réussi et le commit effectué.

        Raises:

            PermissionError : Si le rôle de l'utilisateur n'autorise pas l'opération.

        """

        verb = sql.strip().split()[0].upper() if sql.strip() else ""

        allowed = self._ROLE_DML.get(self.role, frozenset())

        if verb not in allowed:

            allowed_str = ", ".join(sorted(allowed)) or "aucune"

            raise PermissionError(

                f"Le rôle '{self.role}' n'est pas autorisé à exécuter {verb}. "

                f"Opérations DML autorisées : {allowed_str}."

            )

        with self._conn.cursor() as cur:

            cur.execute(sql, params or {})

        self._conn.commit()

        return True

    # ─────────────────────────────────────────────────────────────────────────

    #  Accesseurs

    # ─────────────────────────────────────────────────────────────────────────

    def get_role(self) -> str:

        """Retourne le rôle Oracle de l'utilisateur connecté (ex. 'role_admin')."""

        return self.role

    # ─────────────────────────────────────────────────────────────────────────

    #  Génération du prompt système pour Ollama (délégué à SchemaPromptBuilder)

    # ─────────────────────────────────────────────────────────────────────────

    def get_schema_prompt(self) -> str:

        """Génère le system prompt Ollama via SchemaPromptBuilder.

        La logique de construction du prompt est centralisée dans le module IA.

        Cette méthode est conservée pour la compatibilité avec le code existant.

        """

        import sys, os

        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

        from datax.ai.SchemaPromptBuilder import SchemaPromptBuilder

        return SchemaPromptBuilder(

            role       = self.role,

            schema     = self.schema,

            privileges = self._privileges,

            username   = self.username,

        ).build()

    # ─────────────────────────────────────────────────────────────────────────

    #  Cycle de vie / context manager

    # ─────────────────────────────────────────────────────────────────────────

    def close(self):

        """Ferme proprement la connexion Oracle."""

        if self._conn:

            self._conn.close()

            self._conn = None

    def __enter__(self):

        return self

    def __exit__(self, exc_type, exc_val, exc_tb):

        self.close()

        return False

    def __repr__(self):

        return (

            f"<DatabaseConnection user='{self.username}' "

            f"role='{self.role}' tables={len(self.schema)}>"

        )
