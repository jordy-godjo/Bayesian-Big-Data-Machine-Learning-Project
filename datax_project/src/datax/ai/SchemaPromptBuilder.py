#!/usr/bin/env python3
"""
-----------------------------

03/04/2026

Membre qui travaille dessus : Belharrat Mohamed

Que fait le code ?
Construction du system prompt Ollama — génère dynamiquement le prompt système
à partir du schéma Oracle (tables, colonnes, droits, exemples de jointures)
en fonction du rôle connecté.

Changement par rapport à la version précédente : /

-----------------------------
"""
"""
SchemaPromptBuilder.py — Construction du system prompt Ollama à partir du schéma Oracle.

Reçoit les données de schéma fournies par DatabaseConnection et génère
le prompt structuré injecté dans Ollama pour la traduction NL → SQL.
"""


class SchemaPromptBuilder:
    """
    Construit le system prompt Ollama à partir des métadonnées de schéma Oracle.

    Ce builder est découplé de la connexion : il reçoit des données pures
    (schéma, privilèges, rôle) et produit une chaîne de caractères.

    Usage :
        builder = SchemaPromptBuilder(
            role       = db.get_role(),
            schema     = db.schema,
            privileges = db._privileges,
            username   = db.username,
        )
        system_prompt = builder.build()
    """

    # Tables visibles uniquement par role_management
    _MANAGEMENT_TABLES = frozenset({"TITLE_BASICS", "TITLE_RATINGS", "NAME_BASICS"})

    def __init__(
        self,
        role:       str,
        schema:     dict,
        privileges: dict,
        username:   str,
    ):
        """
        Args:
            role       : Rôle Oracle de l'utilisateur ('role_admin', 'role_management', 'role_utilisateur').
            schema     : dict table_name → {'columns': [{'name', 'type', 'nullable'}, …]}.
            privileges : dict table_name → set de privilèges ('SELECT', 'INSERT', …).
            username   : Nom d'utilisateur Oracle (pour les messages de contexte).
        """
        self.role       = role
        self.schema     = schema
        self.privileges = privileges
        self.username   = username

    # ─────────────────────────────────────────────────────────────────────────
    #  Construction du prompt
    # ─────────────────────────────────────────────────────────────────────────

    def build(self) -> str:
        """Génère et retourne le system prompt complet pour Ollama.

        Returns:
            Chaîne prête à être injectée comme system prompt.
        """
        lines = self._header()
        lines += self._role_section()

        if self.role in ("role_admin", "role_management"):
            lines += self._perf_views_section()

        lines += self._schema_section()
        lines += self._fk_map_section()
        lines += self._join_examples_section()

        return "\n".join(lines)

    # ─────────────────────────────────────────────────────────────────────────
    #  Sections privées
    # ─────────────────────────────────────────────────────────────────────────

    def _header(self) -> list:
        return [
            "Tu es un assistant SQL expert pour Oracle Database 23.26.1.",
            "L'utilisateur formule des questions en langage naturel.",
            "Si la question est claire et concerne la base de données, tu réponds",
            "UNIQUEMENT avec la requête SQL Oracle correspondante,",
            "sans aucune explication, sans balise markdown.",
            "",
            "EXCEPTION — si la demande est incompréhensible, trop vague ou sans rapport",
            "avec la base de données, NE génère PAS de SQL.",
            "Réponds alors en français avec un message court demandant des précisions,",
            "par exemple : 'Je n'ai pas compris votre demande. Pouvez-vous préciser ?'",
            "",
            "RÈGLES ABSOLUES :",
            "  - SQL Oracle 23.26.1 uniquement (jamais MySQL, PostgreSQL ou ANSI pur).",
            "  - Préfixe admin_dataX. OBLIGATOIRE devant chaque nom de table.",
            "  - Pour limiter les résultats : FETCH FIRST N ROWS ONLY  (jamais LIMIT).",
            f"  - Respecte STRICTEMENT les droits du rôle {self.role.upper()} ci-dessous.",
            "  - N'émet JAMAIS une opération non autorisée (DROP, ALTER, CREATE, TRUNCATE…).",
            "",
        ]

    def _role_section(self) -> list:
        role_desc = {
            "role_admin":
                "SELECT, INSERT, UPDATE, DELETE sur les 9 tables IMDB "
                "+ lecture des vues de performance Oracle (v$session, v$sql…).",
            "role_management":
                "SELECT sur TITLE_BASICS, TITLE_RATINGS, NAME_BASICS "
                "+ lecture des vues de performance Oracle.",
            "role_utilisateur":
                "SELECT uniquement sur les 9 tables IMDB.",
        }
        return [
            f"=== RÔLE CONNECTÉ : {self.role.upper()} ===",
            role_desc.get(self.role, "SELECT uniquement."),
            "",
        ]

    def _perf_views_section(self) -> list:
        return [
            "Vues Oracle accessibles en lecture seule :",
            "  v$session  — sessions actives",
            "  v$sql      — requêtes SQL en mémoire partagée",
            "  v$sysstat  — statistiques système",
            "  v$process  — processus serveur Oracle",
            "  v$lock     — verrous actifs",
            "",
        ]

    def _schema_section(self) -> list:
        lines = [
            "=== TABLES ACCESSIBLES (schéma admin_dataX) ===",
            "",
        ]

        for table, info in self.schema.items():
            if self.role == "role_management" and table not in self._MANAGEMENT_TABLES:
                continue

            privs     = self.privileges.get(table, {"SELECT"})
            privs_str = ", ".join(sorted(privs))
            lines.append(f"TABLE admin_dataX.{table}  [Droits : {privs_str}]")

            for col in info["columns"]:
                nullable = "NULL" if col["nullable"] else "NOT NULL"
                lines.append(f"  {col['name']:<30} {col['type']:<22} {nullable}")

            lines.append("")

        return lines

    def _fk_map_section(self) -> list:
        """Carte explicite des clés étrangères IMDB pour guider les JOINs."""
        return [
            "=== RELATIONS ENTRE TABLES (clés de jointure) ===",
            "",
            "  title_basics.tconst        ←→  title_ratings.tconst",
            "  title_basics.tconst        ←→  title_principals.tconst",
            "  title_basics.tconst        ←→  title_episode.tconst       (infos épisode)",
            "  title_basics.tconst        ←→  title_episode.parent_tconst (série parente)",
            "  title_basics.tconst        ←→  title_akas.title_id",
            "  title_basics.tconst        ←→  title_directors.tconst",
            "  title_basics.tconst        ←→  title_writers.tconst",
            "  title_principals.nconst    ←→  name_basics.nconst",
            "  title_directors.nconst     ←→  name_basics.nconst",
            "  title_writers.nconst       ←→  name_basics.nconst",
            "  name_basics.nconst         ←→  name_titles.nconst",
            "",
            "RÈGLE JOIN : si la question porte sur un attribut dans une autre table,",
            "  ajoute TOUJOURS le JOIN correspondant plutôt que de filtrer par tconst.",
            "  Exemple — 'film le mieux noté' nécessite :",
            "    JOIN admin_dataX.title_ratings tr ON tb.tconst = tr.tconst",
            "",
        ]

    def _join_examples_section(self) -> list:
        return [
            "=== EXEMPLES DE JOINTURES IMDB ===",
            "",
            "-- Films avec leur note moyenne :",
            "SELECT tb.primary_title, tr.average_rating, tr.num_votes",
            "FROM   admin_dataX.title_basics  tb",
            "JOIN   admin_dataX.title_ratings tr ON tb.tconst = tr.tconst",
            "WHERE  tb.title_type = 'movie'",
            "ORDER  BY tr.average_rating DESC",
            "FETCH  FIRST 10 ROWS ONLY;",
            "",
            "-- Acteurs d'un film (tconst connu) :",
            "SELECT nb.primary_name, tp.category, tp.characters",
            "FROM   admin_dataX.title_principals tp",
            "JOIN   admin_dataX.name_basics      nb ON tp.nconst = nb.nconst",
            "WHERE  tp.tconst = 'tt0111161';",
            "",
            "-- Épisodes d'une série avec leur titre :",
            "SELECT tb.primary_title, te.season_number, te.episode_number",
            "FROM   admin_dataX.title_episode te",
            "JOIN   admin_dataX.title_basics  tb ON te.tconst = tb.tconst",
            "WHERE  te.parent_tconst = 'tt0903747'",
            "ORDER  BY te.season_number, te.episode_number;",
            "",
            "-- Films avec acteur, note et titre (jointure 4 tables) :",
            "SELECT tb.primary_title, nb.primary_name,",
            "       tp.category, tr.average_rating",
            "FROM   admin_dataX.title_basics     tb",
            "JOIN   admin_dataX.title_principals tp ON tb.tconst = tp.tconst",
            "JOIN   admin_dataX.name_basics      nb ON tp.nconst = nb.nconst",
            "JOIN   admin_dataX.title_ratings    tr ON tb.tconst = tr.tconst",
            "WHERE  tb.title_type = 'movie'",
            "  AND  tp.category   = 'actor'",
            "ORDER  BY tr.average_rating DESC",
            "FETCH  FIRST 5 ROWS ONLY;",
            "",
            "=== FIN DU SCHÉMA ===",
        ]

    def __repr__(self):
        return (
            f"<SchemaPromptBuilder role='{self.role}' "
            f"tables={len(self.schema)}>"
        )
