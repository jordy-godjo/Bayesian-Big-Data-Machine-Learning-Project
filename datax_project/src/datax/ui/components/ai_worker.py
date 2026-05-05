"""
DataX — Worker IA (Production)
Thread de traitement des requêtes NL→SQL.
Crée sa propre connexion Oracle dans le thread (thread-safe),
appelle Ollama (llama3.1) avec le schema prompt,
exécute le SQL sur la base IMDB et retourne les résultats réels.
Fallback simulation si pas de credentials ou pas d'Ollama.
"""

import sys
import os
import re
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from PyQt6.QtCore import QThread, pyqtSignal

# Modèle Ollama à utiliser
OLLAMA_MODEL = "llama3.1:latest"



class AIWorker(QThread):
    """
    Thread qui traduit une question NL en SQL via Ollama,
    exécute le SQL sur Oracle et retourne les vrais résultats.

    Crée sa propre connexion Oracle (thread-safe — oracledb
    interdit le partage de connexion entre threads).

    Signaux :
        result_ready(sql, explication, résultats_table, info)
        error_occurred(message_erreur)
    """
    result_ready   = pyqtSignal(str, str, list, str)
    error_occurred = pyqtSignal(str)

    def __init__(self, question: str, user: str = "",
                 db_conn=None, ai_ctrl=None,
                 db_user: str = "", db_password: str = ""):
        """
        Args:
            question    : Question en langage naturel.
            user        : Nom d'utilisateur (pour affichage).
            db_conn     : Instance DatabaseConnection (pour le schéma, thread principal).
            ai_ctrl     : Réservé pour usage futur.
            db_user     : Login Oracle (pour créer une connexion thread-safe).
            db_password : Mot de passe Oracle.
        """
        super().__init__()
        self.question = question
        self.user = user
        self._db_conn = db_conn
        self._ai_ctrl = ai_ctrl
        self._db_user = db_user
        self._db_password = db_password

    def run(self):
        try:
            if self._db_conn is not None:
                self._run_with_ollama()
            else:
                self.error_occurred.emit("Aucune connexion Oracle active.")
        except Exception as exc:
            traceback.print_exc()
            self.error_occurred.emit(f"Erreur critique du Worker IA: {exc}")

    # ─────────────────────────────────────────────────
    #  Mode Production : Ollama + Oracle (IMDB)
    # ─────────────────────────────────────────────────
    def _run_with_ollama(self):
        """
        Pipeline (thread worker) :
          1. Appel du module AIModuleController (dossier 'ai') pour la traduction
          2. Nettoyage local du SQL via _clean_sql
          3. Exécution finale sur Oracle
        """
        db = self._db_conn

        # 1. Obtenir ou instancier le contrôleur IA sans modifier le module 'ai'
        if self._ai_ctrl is None:
            from datax.ai.AIModuleController import AIModuleController
            self._ai_ctrl = AIModuleController(db, ollama_model=OLLAMA_MODEL)
            
            # --- MONKEY PATCH ---
            # Le QueryInspector du dossier 'db' n'a pas la méthode .inspect() 
            # attendue par le module 'ai'. On va donc patcher l'instance 
            # à la volée en utilisant les fonctions internes du module 'ai'.
            from datax.ai.test_nl_translator import check_rbac, validate_sql_syntax
            
            class SafeInspector:
                def __init__(self, rbac_config):
                    self.rbac = rbac_config
                def inspect(self, sql):
                    # Astuce : le check_rbac du module AI extrait mal les noms de tables s'il y a un schéma (admin_dataX.).
                    # On retire donc 'admin_dataX.' juste pour l'analyse des droits !
                    import re
                    sql_for_rbac = re.sub(r'(?i)admin_dataX\.', '', sql)
                    return {
                        "syntax": validate_sql_syntax(sql),
                        "rbac": check_rbac(sql_for_rbac, self.rbac),
                    }
                    
            # On remplace dynamiquement l'inspecteur défectueux !
            rbac_config = self._ai_ctrl._build_rbac(db)
            self._ai_ctrl.session._inspector = SafeInspector(rbac_config)

        # 2. Traduire la question via le module AI
        result = self._ai_ctrl.ask(self.question)
        raw_sql = result.get("sql", "")
        status = result.get("status", "error")

        # 3. Extraire et nettoyer le SQL avec notre méthode UI locale
        sql = self._clean_sql(raw_sql)

        # Déterminer si on doit afficher le SQL dans l'UI
        role = db.get_role() if hasattr(db, 'get_role') else ""
        ui_sql = sql if role == "role_admin" else ""

        # Gestion des erreurs de l'Inspecteur de Sécurité du module AI
        if status in ["error", "blocked", "invalid"]:
            # On récupère la bonne raison selon le type d'erreur
            insp = result.get('inspection', {})
            error_msg = insp.get('rbac', {}).get('reason', '') if status == "blocked" else insp.get('syntax', {}).get('reason', '')
            if not error_msg:
                error_msg = insp.get('error_reason', 'Aucune raison spécifiée')
                
            expl = f"⚠ Requête [{status.upper()}] par l'inspecteur AI :\n{error_msg}"
            if ui_sql:
                expl += f"\n\nSQL :\n{ui_sql}"
            self.result_ready.emit(ui_sql, expl, [], "Opération Bloquée")
            return

        if not sql:
            self.result_ready.emit("", f"Le modèle a répondu :\n\n{raw_sql}", [], "Aucun SQL")
            return

        # 4. Exécuter le SQL sur Oracle via le module Database
        from datax.db.DatabaseModuleController import DatabaseModuleController
        db_ctrl = DatabaseModuleController(db_connection=db)
        
        results = []
        expl = ""
        complexity = ""

        try:
            db_res = db_ctrl.process_query(sql)
            
            if db_res.get("status") != "success":
                raise Exception(db_res.get("message", "Erreur inconnue du module DB."))
                
            data_dict = db_res.get("data", {})
            rows = data_dict.get("results", []) if isinstance(data_dict, dict) else []
            total = data_dict.get("count", len(rows)) if isinstance(data_dict, dict) else 0

            if rows:
                headers = list(rows[0].keys())
                results = [headers]
                for row in rows:
                    results.append([self._format_cell(v) for v in row.values()])

                expl = f"✓ {db_res.get('message', 'Requête exécutée')} avec succès — {total} résultat(s)."
            else:
                expl = f"✓ {db_res.get('message', 'Requête exécutée')} — aucun résultat/donnée retourné."

            complexity = f"{total} ligne(s) · Oracle IMDB via Module DB"

        except Exception as db_err:
            err_msg = str(db_err)
            if len(err_msg) > 300:
                err_msg = err_msg[:300] + "…"
            expl = f"⚠ Erreur d'exécution (Module DB) :\n{err_msg}"
            complexity = "Refusé / Erreur"

        self.result_ready.emit(ui_sql, expl, results, complexity)

    # ─────────────────────────────────────────────────
    #  Nettoyage du SQL retourné par le modèle
    # ─────────────────────────────────────────────────
    @staticmethod
    def _clean_sql(raw: str) -> str:
        """
        Extrait le SQL pur de la réponse du modèle.
        Gère : blocs ```sql ... ```, texte avant/après, points-virgules.
        """
        # 1. Extraire le contenu d'un bloc ```sql ... ``` ou ``` ... ```
        code_block = re.search(r"```(?:sql)?\s*\n?(.*?)```", raw, re.DOTALL | re.IGNORECASE)
        if code_block:
            sql = code_block.group(1).strip()
        else:
            sql = raw.strip()

        # 2. Si le texte ne commence pas par un mot-clé SQL, tenter d'extraire
        sql_keywords = ("SELECT", "INSERT", "UPDATE", "DELETE", "WITH", "MERGE")
        if not sql.upper().startswith(sql_keywords):
            for line in sql.split("\n"):
                if line.strip().upper().startswith(sql_keywords):
                    idx = sql.index(line)
                    sql = sql[idx:]
                    break
            else:
                return ""

        # 3. Retirer le point-virgule final (Oracle execute() n'en veut pas)
        sql = sql.rstrip().rstrip(";")

        return sql

    # ─────────────────────────────────────────────────
    #  Formatage des cellules
    # ─────────────────────────────────────────────────
    @staticmethod
    def _format_cell(value) -> str:
        """Convertit une valeur Oracle en string lisible."""
        if value is None:
            return "—"
        if isinstance(value, float):
            if value == int(value):
                return str(int(value))
            return f"{value:.2f}"
        return str(value)

