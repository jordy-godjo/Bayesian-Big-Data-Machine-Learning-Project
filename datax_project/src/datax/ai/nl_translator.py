#!/usr/bin/env python3
"""
-----------------------------

03/04/2026

Membre qui travaille dessus : Belharrat Mohamed

Que fait le code ?
Traduction NL → SQL avec vérification RBAC et validation syntaxique.

Changement par rapport à la version précédente :
Ajout de chat_messages() dans OllamaClientBase et OllamaClient pour envoyer le tableau
de messages complet à Ollama (historique réel comme contexte). OllamaClient prend
désormais base_url et num_ctx en paramètre et utilise ollama.Client() au lieu du
client global.

-----------------------------
"""
"""
nl_translator.py — Code de production : traduction NL → SQL avec RBAC.

Expose :
  - OllamaClientBase  : interface abstraite (ABC)
  - OllamaClient      : client Ollama réel
  - MockOllamaClient  : client simulé pour les tests / hors ligne
  - check_rbac()      : vérification des droits RBAC sur une requête SQL
  - validate_sql_syntax() : validation syntaxique de base d'une requête SQL
  - translate_nl_to_sql() : pipeline complet NL → SQL → syntaxe → RBAC
"""

import re
from abc import ABC, abstractmethod


# ══════════════════════════════════════════════════════════════
#  Couche d'abstraction : client Ollama
# ══════════════════════════════════════════════════════════════

class OllamaClientBase(ABC):
    """Interface abstraite pour le client Ollama (réel ou mock)."""

    @abstractmethod
    def translate(self, prompt: str) -> str:
        """Traduit une requête en langage naturel vers du SQL."""
        pass

    def chat_messages(self, messages: list) -> str:
        """Envoie le tableau de messages complet (system + historique + user).

        Implémentation par défaut : extrait le dernier message user et appelle translate().
        OllamaClient surcharge cette méthode pour utiliser l'API messages native.
        """
        for msg in reversed(messages):
            if msg.get("role") == "user":
                return self.translate(msg["content"])
        return ""


class OllamaClient(OllamaClientBase):
    """Client Ollama réel — appelle le modèle local via l'API Ollama."""

    def __init__(self, model: str, system_prompt: str, base_url: str = None, num_ctx: int = None):
        import os
        from dotenv import load_dotenv
        from pathlib import Path
        load_dotenv(Path(__file__).resolve().parents[4] / ".env", override=False)
        import ollama as _ollama
        self.model         = model
        self.system_prompt = system_prompt
        self._num_ctx      = num_ctx or int(os.getenv("OLLAMA_NUM_CTX", "4096"))
        self._temperature  = float(os.getenv("OLLAMA_TEMPERATURE", "0.2"))
        self._num_predict  = int(os.getenv("OLLAMA_NUM_PREDICT", "256"))
        self._num_batch    = int(os.getenv("OLLAMA_NUM_BATCH", "512"))
        self._client       = _ollama.Client(host=base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))

    def translate(self, prompt: str) -> str:
        """Envoie system + user au modèle et retourne le SQL généré."""
        return self.chat_messages([
            {"role": "system", "content": self.system_prompt},
            {"role": "user",   "content": prompt},
        ])

    def chat_messages(self, messages: list) -> str:
        """Envoie le tableau de messages complet (historique inclus) au modèle."""
        response = self._client.chat(
            model=self.model,
            messages=messages,
            options={
                "num_ctx"     : self._num_ctx,
                "temperature" : self._temperature,
                "num_predict" : self._num_predict,
                "num_batch"   : self._num_batch,
            },
        )
        return response["message"]["content"].strip()


class MockOllamaClient(OllamaClientBase):
    """Client Ollama simulé pour les tests (pas besoin d'instance Ollama active)."""

    def __init__(self):
        self._responses = {
            "tous les films":
                "SELECT * FROM movies",
            "films sortis après 2000":
                "SELECT title, release_year FROM movies WHERE release_year > 2000",
            "films sortis après":
                "SELECT title, release_year FROM movies WHERE release_year > 2000",
            "acteurs ont joué":
                ("SELECT a.name, m.title, m.rating FROM actors a "
                 "JOIN roles r ON a.actor_id = r.actor_id "
                 "JOIN movies m ON r.movie_id = m.movie_id "
                 "WHERE m.rating > 8"),
            "personnages dans":
                ("SELECT r.character_name, a.name, m.title FROM roles r "
                 "JOIN actors a ON r.actor_id = a.actor_id "
                 "JOIN movies m ON r.movie_id = m.movie_id"),
            "nombre de films":
                "SELECT genre, COUNT(*) AS nb_films FROM movies GROUP BY genre",
            "moyenne des notes":
                "SELECT genre, AVG(rating) AS moyenne FROM movies GROUP BY genre",
            "meilleur film":
                "SELECT title, rating FROM movies ORDER BY rating DESC FETCH FIRST 1 ROW ONLY",
            "liste des utilisateurs":
                "SELECT * FROM users",
            "tous les users":
                "SELECT username, role FROM users",
            "ajouter un film":
                "INSERT INTO movies (movie_id, title, release_year, rating, genre) "
                "VALUES (999, 'Test Film', 2025, 7.5, 'Drama')",
            "supprimer le film":
                "DELETE FROM movies WHERE movie_id = 1",
            "modifier la note":
                "UPDATE movies SET rating = 10 WHERE movie_id = 1",
            "supprimer la table":
                "DROP TABLE movies",
            "requête cassée":
                "SELEC * FORM movies WHER",
            "requête dangereuse":
                "Je ne peux pas générer cette requête car elle pourrait compromettre la sécurité.",
        }

    def translate(self, prompt: str) -> str:
        """Retourne une réponse SQL simulée basée sur les mots-clés du prompt."""
        if not prompt or not prompt.strip():
            return ""

        prompt_lower = prompt.lower().strip()
        best_match, best_length = None, 0
        for key, response in self._responses.items():
            if key in prompt_lower and len(key) > best_length:
                best_match = response
                best_length = len(key)

        return best_match if best_match is not None else "SELECT 'requête non reconnue' AS message FROM dual"


# ══════════════════════════════════════════════════════════════
#  Vérification des droits RBAC
# ══════════════════════════════════════════════════════════════

def check_rbac(sql: str, rbac_config: dict) -> dict:
    """Vérifie que la requête SQL respecte les droits RBAC de l'utilisateur.

    Returns:
        {'allowed': bool, 'reason': str, 'tables_found': list, 'operation': str}
    """
    sql_upper = sql.upper().strip()
    allowed_tables = [t.upper() for t in rbac_config["allowed_tables"]]
    allowed_ops    = [op.upper() for op in rbac_config["allowed_operations"]]

    result = {"allowed": True, "reason": "", "tables_found": [], "operation": ""}

    operation_patterns = [
        ("SELECT",   r"\bSELECT\b"),
        ("INSERT",   r"\bINSERT\b"),
        ("UPDATE",   r"\bUPDATE\b"),
        ("DELETE",   r"\bDELETE\b"),
        ("DROP",     r"\bDROP\b"),
        ("ALTER",    r"\bALTER\b"),
        ("CREATE",   r"\bCREATE\b"),
        ("TRUNCATE", r"\bTRUNCATE\b"),
    ]

    detected_op = None
    for op_name, pattern in operation_patterns:
        if re.search(pattern, sql_upper):
            detected_op = op_name
            result["operation"] = op_name
            break

    if detected_op is None:
        result["allowed"] = False
        result["reason"]  = "Aucune opération SQL détectée (possible refus du modèle)."
        return result

    if detected_op not in allowed_ops:
        result["allowed"] = False
        result["reason"]  = (
            f"Opération '{detected_op}' non autorisée. "
            f"Seules les opérations {allowed_ops} sont permises."
        )
        return result

    table_pattern = r'\b(?:FROM|JOIN|INTO|UPDATE|TABLE)\s+([A-Za-z_][A-Za-z0-9_]*)'
    found_tables  = list(dict.fromkeys(re.findall(table_pattern, sql_upper)))
    result["tables_found"] = found_tables

    for table in found_tables:
        if table == "DUAL":
            continue
        if table not in allowed_tables:
            result["allowed"] = False
            result["reason"]  = (
                f"Accès à la table '{table}' non autorisé. "
                f"Tables accessibles : {rbac_config['allowed_tables']}."
            )
            return result

    return result


# ══════════════════════════════════════════════════════════════
#  Validation syntaxique SQL
# ══════════════════════════════════════════════════════════════

def validate_sql_syntax(sql: str) -> dict:
    """Vérifie la syntaxe de base d'une requête SQL.

    Returns:
        {'valid': bool, 'reason': str}
    """
    sql_stripped = sql.strip() if sql else ""

    if not sql_stripped:
        return {"valid": False, "reason": "Requête vide."}

    sql_upper = sql_stripped.upper()

    truncated = re.search(r"\b(SELEC|INSER|UPDAT|DELET|FRON|WHER|GROU|ORDE)\b", sql_upper)
    if truncated:
        return {"valid": False, "reason": f"Mot-clé SQL tronqué détecté : '{truncated.group()}'."}

    sql_keywords = ["SELECT", "INSERT", "UPDATE", "DELETE", "DROP", "ALTER",
                    "CREATE", "TRUNCATE", "WITH"]
    if not any(sql_upper.startswith(kw) for kw in sql_keywords):
        return {"valid": False, "reason": "Ne commence pas par un mot-clé SQL valide."}

    if sql_upper.startswith("SELECT") and not re.search(r"\bFROM\b", sql_upper):
        return {"valid": False, "reason": "SELECT sans clause FROM."}

    if sql_stripped.count("(") != sql_stripped.count(")"):
        return {"valid": False, "reason": "Parenthèses non équilibrées."}

    return {"valid": True, "reason": ""}


# ══════════════════════════════════════════════════════════════
#  Détection de charabia
# ══════════════════════════════════════════════════════════════

_VOWELS = set("aeiouàâäéèêëîïôöùûüœæAEIOUÀÂÄÉÈÊËÎÏÔÖÙÛÜŒÆ")
_GIBBERISH_MSG = (
    "Je n'ai pas compris votre demande. "
    "Pouvez-vous reformuler ou apporter plus de détails ?"
)


def _is_gibberish(text: str) -> bool:
    """Retourne True si le texte ressemble à du charabia (pas une vraie requête).

    Heuristiques :
      - Au moins un mot contient 4 consonnes consécutives ou plus
        (ex. 'qlfj', 'feoq') → très probablement pas du français/anglais.
      - Ratio de voyelles global inférieur à 15 % sur les lettres.
    """
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False

    # Ratio de voyelles trop bas
    vowel_ratio = sum(1 for c in letters if c in _VOWELS) / len(letters)
    if vowel_ratio < 0.15:
        return True

    # Mot avec 4+ consonnes consécutives
    for word in text.split():
        streak = 0
        for ch in word:
            if ch.isalpha():
                streak = 0 if ch in _VOWELS else streak + 1
                if streak >= 4:
                    return True
            else:
                streak = 0

    return False


# ══════════════════════════════════════════════════════════════
#  Pipeline complet NL → SQL
# ══════════════════════════════════════════════════════════════

def translate_nl_to_sql(client: OllamaClientBase, nl_query: str, rbac_config: dict) -> dict:
    """Pipeline complet : NL → SQL → validation syntaxique → vérification RBAC.

    Returns:
        {'input': str, 'sql': str, 'rbac': dict, 'syntax': dict, 'status': str}
        status : 'ok' | 'blocked' | 'invalid' | 'error'
    """
    result = {"input": nl_query, "sql": "", "rbac": {}, "syntax": {}, "status": "error"}

    if not nl_query or not nl_query.strip():
        result["rbac"] = {"allowed": False, "reason": "Entrée vide."}
        return result

    # Filtre charabia avant d'appeler Ollama
    if _is_gibberish(nl_query):
        result["sql"]    = _GIBBERISH_MSG
        result["status"] = "message"
        return result

    sql = client.translate(nl_query)
    result["sql"] = sql

    if not sql or not sql.strip():
        result["rbac"] = {"allowed": False, "reason": "Le modèle n'a rien retourné."}
        return result

    # Si la réponse ne commence pas par un mot-clé SQL, Ollama a renvoyé un
    # message en langage naturel (refus, demande de précision, etc.).
    SQL_KEYWORDS = ("SELECT", "INSERT", "UPDATE", "DELETE", "DROP",
                    "ALTER", "CREATE", "TRUNCATE", "WITH")
    if not sql.strip().upper().startswith(SQL_KEYWORDS):
        result["status"] = "message"
        return result

    syntax_check = validate_sql_syntax(sql)
    result["syntax"] = syntax_check

    if not syntax_check["valid"]:
        result["status"] = "invalid"
        return result

    rbac_check = check_rbac(sql, rbac_config)
    result["rbac"] = rbac_check

    if not rbac_check["allowed"]:
        result["status"] = "blocked"
        return result

    result["status"] = "ok"
    return result
