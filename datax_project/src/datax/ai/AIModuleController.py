#!/usr/bin/env python3
"""
-----------------------------

03/04/2026

Membre qui travaille dessus : Belharrat Mohamed

Que fait le code ?
Contrôleur principal du module IA — point d'entrée unique pour l'UI et les tests.

Changement par rapport à la version précédente :
Intégration de OllamaInitializer (check/démarrage serveur + préchauffage) et chargement
de la session JSON persistante de l'utilisateur au moment de la connexion.
La sauvegarde est désormais gérée ici après chaque échange
(le controller est le seul responsable des I/O).

-----------------------------
"""
"""
AIModuleController.py — Contrôleur principal du module IA DataX.

Orchestre :
  - SchemaPromptBuilder  : génération du system prompt Ollama
  - OllamaClient         : appels au modèle de langage
  - ChatSession          : historique et traduction NL → SQL
  - DiagnosticAgent      : diagnostic Oracle (rôles admin/management)
  - QueryInspector       : vérification RBAC + syntaxe SQL

Le contrôleur est le seul point d'entrée pour l'UI ou les tests d'intégration.
Il reçoit une instance DatabaseConnection déjà ouverte.

Usage :
    from datax.db.DatabaseConnection import DatabaseConnection
    from datax.ai.AIModuleController import AIModuleController

    with DatabaseConnection(username="admin_dataX", password="L3N1") as db:
        ctrl = AIModuleController(db, ollama_model="sqlcoder")
        result = ctrl.ask("Quels sont les 10 films les mieux notés ?")
        print(result["sql"])

        # Diagnostic (admin/management uniquement)
        if ctrl.has_diagnostic:
            print(ctrl.diagnostic_summary())
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datax.ai.SchemaPromptBuilder import SchemaPromptBuilder
from datax.ai.ChatSession import ChatSession
from datax.ai.DiagnosticAgent import DiagnosticAgent
from datax.ai.OllamaInitializer import init_ollama, load_user_session, save_user_session
from datax.ai.nl_translator import OllamaClient, MockOllamaClient
from datax.db.QueryInspector import QueryInspector


class AIModuleController:
    """
    Contrôleur du module IA DataX.

    Attributs publics :
        has_diagnostic (bool) : True si le rôle permet l'accès aux vues v$.
        session        (ChatSession) : session de chat active.
    """

    def __init__(self, db, ollama_model: str = "sqlcoder", mock: bool = False):
        """
        Initialise tous les composants IA à partir de la connexion Oracle.

        Séquence d'initialisation :
          1. Vérifier/démarrer Ollama et préchauffer le modèle (sauf mock).
          2. Construire le system prompt depuis le schéma Oracle courant.
          3. Charger la session JSON persistante de l'utilisateur.
          4. Créer le client Ollama, le QueryInspector et la ChatSession.
          5. Initialiser le DiagnosticAgent si le rôle le permet.

        Args:
            db           : Instance DatabaseConnection déjà connectée.
            ollama_model : Nom du modèle Ollama à utiliser.
            mock         : Si True, utilise MockOllamaClient (tests / hors ligne).
        """
        self._db    = db
        self._model = ollama_model

        # 1. Initialisation Ollama (check serveur + préchauffage)
        if not mock:
            init_ollama(model=ollama_model)

        # 2. Construire le system prompt à partir du schéma Oracle courant
        builder = SchemaPromptBuilder(
            role       = db.get_role(),
            schema     = db.schema,
            privileges = db._privileges,
            username   = db.username,
        )
        system_prompt = builder.build()

        # 3. Charger la session persistante de l'utilisateur (JSON → messages)
        messages = load_user_session(
            username      = db.username,
            system_prompt = system_prompt,
        ) if not mock else [{"role": "system", "content": system_prompt}]

        # 4a. Client Ollama (réel ou mock)
        if mock:
            client = MockOllamaClient()
        else:
            client = OllamaClient(model=ollama_model, system_prompt=system_prompt)

        # 4b. QueryInspector avec RBAC déduit de la connexion
        rbac_config = self._build_rbac(db)
        inspector   = QueryInspector(rbac_config)

        # 4c. Session de chat avec historique pré-chargé
        self.session = ChatSession(
            client    = client,
            inspector = inspector,
            username  = db.username,
            messages  = messages,
        )

        # 5. DiagnosticAgent (optionnel — admin/management seulement)
        self._diagnostic: DiagnosticAgent | None = None
        try:
            self._diagnostic = DiagnosticAgent(db)
        except PermissionError:
            pass   # role_utilisateur : pas d'accès diagnostic

    # ─────────────────────────────────────────────────────────────────────────
    #  Interface principale
    # ─────────────────────────────────────────────────────────────────────────

    def ask(self, nl_query: str) -> dict:
        """Traduit une question en SQL, puis persiste la session sur disque.

        Args:
            nl_query : Question en langage naturel (français).

        Returns:
            Voir ChatSession.ask() — dict avec 'input', 'sql', 'status', …
        """
        result = self.session.ask(nl_query)
        # Persistence après chaque échange (controller = seul responsable des I/O)
        save_user_session(
            username = self._db.username,
            messages = self.session.get_messages(),
        )
        return result

    def reset(self):
        """Efface l'historique de la session et met à jour le fichier JSON."""
        self.session.clear_history()
        save_user_session(
            username = self._db.username,
            messages = self.session.get_messages(),
        )

    def get_history(self) -> list:
        """Retourne l'historique des échanges de la session (sans message système)."""
        return self.session.get_history()

    # ─────────────────────────────────────────────────────────────────────────
    #  Diagnostic Oracle
    # ─────────────────────────────────────────────────────────────────────────

    @property
    def has_diagnostic(self) -> bool:
        """True si l'agent de diagnostic est disponible pour ce rôle."""
        return self._diagnostic is not None

    def diagnostic_report(self) -> dict:
        """Retourne le rapport de diagnostic complet.

        Raises:
            PermissionError : Si le rôle n'autorise pas le diagnostic.
        """
        if self._diagnostic is None:
            raise PermissionError(
                f"Le rôle '{self._db.get_role()}' n'a pas accès au diagnostic Oracle."
            )
        return self._diagnostic.full_report()

    def diagnostic_summary(self) -> str:
        """Retourne un résumé texte du diagnostic Oracle.

        Raises:
            PermissionError : Si le rôle n'autorise pas le diagnostic.
        """
        if self._diagnostic is None:
            raise PermissionError(
                f"Le rôle '{self._db.get_role()}' n'a pas accès au diagnostic Oracle."
            )
        return self._diagnostic.summary()

    # ─────────────────────────────────────────────────────────────────────────
    #  Utilitaires
    # ─────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _build_rbac(db) -> dict:
        """Construit la configuration RBAC depuis la connexion Oracle."""
        role = db.get_role()

        # Opérations DML autorisées par rôle
        role_ops = {
            "role_admin":       ["SELECT", "INSERT", "UPDATE", "DELETE"],
            "role_management":  ["SELECT"],
            "role_utilisateur": ["SELECT"],
        }

        allowed_tables = list(db.schema.keys())

        # role_management : restreindre aux 3 tables autorisées
        if role == "role_management":
            management_tables = {"TITLE_BASICS", "TITLE_RATINGS", "NAME_BASICS"}
            allowed_tables = [t for t in allowed_tables if t in management_tables]

        return {
            "user"              : db.username,
            "role"              : role,
            "allowed_tables"    : allowed_tables,
            "allowed_operations": role_ops.get(role, ["SELECT"]),
        }

    def __repr__(self):
        diag = "oui" if self.has_diagnostic else "non"
        return (
            f"<AIModuleController "
            f"user='{self._db.username}' "
            f"role='{self._db.get_role()}' "
            f"model='{self._model}' "
            f"diagnostic={diag}>"
        )
