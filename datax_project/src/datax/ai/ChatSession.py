#!/usr/bin/env python3
"""
-----------------------------

03/04/2026

Membre qui travaille dessus : Belharrat Mohamed

Que fait le code ?
Session de conversation NL → SQL — maintient le tableau de messages en mémoire
et délègue la persistence au contrôleur.

Changement par rapport à la version précédente :
Passage du contexte glissant (texte embedé dans le prompt) à un vrai tableau de messages
API Ollama. L'historique est maintenant passé directement à chat_messages() au lieu
d'être reformaté en texte. Ajout de get_messages() pour exposer le tableau au contrôleur.

-----------------------------
"""
"""
ChatSession.py — Session de chat NL → SQL avec historique persistant.

Maintient le tableau de messages complet (system + échanges user/assistant)
en mémoire pendant la session et le persiste sur disque via OllamaInitializer.

Chaque appel à ask() :
  1. Ajoute la question au tableau de messages.
  2. Envoie le tableau complet à Ollama (historique = contexte réel).
  3. Vérifie la syntaxe et les droits via QueryInspector.
  4. Ajoute la réponse au tableau et sauvegarde le JSON.
  5. Retourne un dict de résultat complet.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datax.ai.nl_translator import OllamaClientBase, _is_gibberish, _GIBBERISH_MSG
from datax.db.QueryInspector import QueryInspector


class ChatSession:
    """
    Session de conversation NL → SQL avec mémoire persistante des échanges.

    Usage :
        session = ChatSession(
            client    = OllamaClient(model="llama3.1:8b", system_prompt=prompt),
            inspector = QueryInspector(rbac_config),
            username  = "admin_dataX",
            messages  = load_user_session("admin_dataX", prompt),  # historique chargé
        )
        result = session.ask("Quels sont les 10 films les mieux notés ?")
        result = session.ask("Montre-moi les 5 suivants")   # contexte réel via messages
    """

    # Nombre maximum d'échanges (paires user/assistant) conservés
    _MAX_HISTORY = 10

    def __init__(
        self,
        client:    OllamaClientBase,
        inspector: QueryInspector,
        username:  str  = None,
        messages:  list = None,
    ):
        """
        Args:
            client    : Instance OllamaClient (réel ou mock).
            inspector : Instance QueryInspector initialisée avec le bon RBAC.
            username  : Nom d'utilisateur Oracle — sert à nommer le fichier JSON.
            messages  : Tableau de messages pré-chargé [system, user, assistant, …].
                        Si None, démarre avec un tableau vide (pas de persistance).
        """
        self._client    = client
        self._inspector = inspector
        self._username  = username
        # _messages inclut le message système en position 0
        self._messages: list = messages if messages is not None else []

    # ─────────────────────────────────────────────────────────────────────────
    #  Interface principale
    # ─────────────────────────────────────────────────────────────────────────

    def ask(self, nl_query: str) -> dict:
        """Traduit une question NL en SQL, vérifie les droits, et mémorise l'échange.

        Args:
            nl_query : Question de l'utilisateur en langage naturel.

        Returns:
            {
              'input'        : str,   question originale
              'sql'          : str,   SQL généré
              'inspection'   : dict,  résultat QueryInspector.inspect()
              'status'       : str,   'ok' | 'blocked' | 'invalid' | 'error'
              'history_size' : int,   nombre d'échanges en mémoire (hors system)
            }
        """
        if not nl_query or not nl_query.strip():
            return {
                "input"        : nl_query,
                "sql"          : "",
                "inspection"   : {"ok": False, "error_reason": "Entrée vide."},
                "status"       : "error",
                "history_size" : self._exchange_count(),
            }

        # Filtre charabia avant d'appeler Ollama
        if _is_gibberish(nl_query):
            return {
                "input"        : nl_query,
                "sql"          : _GIBBERISH_MSG,
                "inspection"   : {},
                "status"       : "message",
                "history_size" : self._exchange_count(),
            }

        # 1. Ajouter la question au tableau de messages
        self._messages.append({"role": "user", "content": nl_query})

        # 2. Envoyer le tableau complet à Ollama (historique réel comme contexte)
        try:
            sql = self._client.chat_messages(self._messages)
        except Exception as exc:
            self._messages.pop()  # annule l'ajout si erreur
            return {
                "input"        : nl_query,
                "sql"          : "",
                "inspection"   : {"ok": False, "error_reason": f"Erreur Ollama : {exc}"},
                "status"       : "error",
                "history_size" : self._exchange_count(),
            }

        # 3. Vérification syntaxe + RBAC
        inspection = self._inspector.inspect(sql)

        # 4. Déterminer le statut
        SQL_KEYWORDS = ("SELECT", "INSERT", "UPDATE", "DELETE", "DROP",
                        "ALTER", "CREATE", "TRUNCATE", "WITH")
        if not sql or not sql.strip():
            status = "error"
        elif not sql.strip().upper().startswith(SQL_KEYWORDS):
            status = "message"
        elif not inspection["syntax"].get("valid", True):
            status = "invalid"
        elif not inspection["rbac"].get("allowed", True):
            status = "blocked"
        else:
            status = "ok"

        # 5. Enregistrer la réponse dans le tableau
        self._messages.append({"role": "assistant", "content": sql})

        # Tronquer si nécessaire : garder system (index 0) + _MAX_HISTORY paires
        self._trim()

        return {
            "input"        : nl_query,
            "sql"          : sql,
            "inspection"   : inspection,
            "status"       : status,
            "history_size" : self._exchange_count(),
        }

    # ─────────────────────────────────────────────────────────────────────────
    #  Gestion de l'historique
    # ─────────────────────────────────────────────────────────────────────────

    def clear_history(self):
        """Efface l'historique des échanges en conservant le message système."""
        system = [m for m in self._messages if m.get("role") == "system"]
        self._messages = system

    def get_history(self) -> list:
        """Retourne une copie des échanges user/assistant (sans le message système).

        Returns:
            Liste de dicts [{'role': 'user'|'assistant', 'content': str}, …].
        """
        return [m for m in self._messages if m.get("role") != "system"]

    def get_messages(self) -> list:
        """Retourne une copie du tableau de messages complet (system inclus)."""
        return list(self._messages)

    def update_inspector(self, rbac_config: dict):
        """Met à jour la configuration RBAC du QueryInspector (ex. après reconnexion)."""
        self._inspector.update_rbac(rbac_config)

    # ─────────────────────────────────────────────────────────────────────────
    #  Helpers privés
    # ─────────────────────────────────────────────────────────────────────────

    def _exchange_count(self) -> int:
        """Nombre d'échanges user/assistant en mémoire."""
        return sum(1 for m in self._messages if m.get("role") == "user")

    def _trim(self):
        """Garde le message système + les _MAX_HISTORY dernières paires."""
        system   = [m for m in self._messages if m.get("role") == "system"]
        history  = [m for m in self._messages if m.get("role") != "system"]
        max_msgs = self._MAX_HISTORY * 2
        if len(history) > max_msgs:
            history = history[-max_msgs:]
        self._messages = system + history

    def __repr__(self):
        return (
            f"<ChatSession user='{self._username}' "
            f"exchanges={self._exchange_count()} "
            f"inspector={self._inspector!r}>"
        )
