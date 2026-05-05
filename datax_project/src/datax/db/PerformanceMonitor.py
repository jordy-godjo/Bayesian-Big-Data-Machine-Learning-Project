import json
import os
from pathlib import Path


class PerformanceMonitor:
    """
    Analyse les snapshots de performance générés par le collector
    et surveille l'état de santé de la base Oracle.
    """

    def __init__(self, data_dir="data/"):
        # On définit le chemin où collector.py enregistre les JSON
        self.__data_dir = Path(data_dir)
        self.__last_analysis = {}

    def _get_latest_snapshot_path(self) -> Path:
        """ Trouve le fichier JSON le plus récent dans le dossier data. """
        files = list(self.__data_dir.glob("snapshot_*.json"))
        if not files:
            return None
        # On trie par date de création pour avoir le dernier
        return max(files, key=os.path.getctime)

    def get_current_health_status(self) -> dict:
        """
        Lit le dernier snapshot et retourne un diagnostic simple.
        """
        path = self._get_latest_snapshot_path()
        if not path:
            return {"status": "unknown", "message": "Aucune donnée de performance disponible."}

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            # --- ANALYSE INTELLIGENTE ---
            # 1. On compte les sessions actives
            active_count = len(data.get("active_sessions", []))

            # 2. On vérifie s'il y a des verrous (locks)
            lock_count = len(data.get("locks", []))

            # 3. On définit un statut global
            status = "Excellent"
            if active_count > 10: status = "Chargé"
            if lock_count > 0: status = "Critique (Bloquage détecté)"

            return {
                "status": status,
                "active_sessions": active_count,
                "locks": lock_count,
                "last_update": data.get("timestamp"),
                "top_query_id": data.get("top_sql", [{}])[0].get("sql_id", "N/A")
            }

        except Exception as e:
            return {"status": "error", "message": f"Erreur d'analyse : {e}"}

    def is_database_overloaded(self) -> bool:
        """
        Fonction de sécurité : retourne True si la base est trop lente.
        """
        health = self.get_current_health_status()
        # Si plus de 20 sessions ou des verrous, on considère que c'est surchargé
        return health.get("active_sessions", 0) > 20 or health.get("locks", 0) > 0