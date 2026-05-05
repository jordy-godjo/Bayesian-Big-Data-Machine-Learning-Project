#!/usr/bin/env python3
"""
main.py — Point d'entrée DataX L3N1.

Centralise toutes les informations de connexion utilisées par les
contrôleurs (DatabaseConnection, AIModuleController, collector…).
Les valeurs sont lues depuis le fichier .env si disponible, avec
des valeurs par défaut correspondant à l'environnement de développement.

Usage :
    python main.py
"""

import os
import sys

# Chargement du fichier .env (si python-dotenv est installé)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv facultatif ; les variables d'environnement système suffisent

# ── Chemin source ─────────────────────────────────────────────────────────────

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

# ── Configuration Oracle ──────────────────────────────────────────────────────

ORACLE_HOST     = os.getenv("ORACLE_HOST",     "localhost")
ORACLE_PORT     = int(os.getenv("ORACLE_PORT", "1521"))
ORACLE_SERVICE  = os.getenv("ORACLE_SERVICE",  "FREEPDB1")

# Compte système (utilisé par le collecteur de métriques)
ORACLE_SYS_USER     = os.getenv("ORACLE_USER",     "sys")
ORACLE_SYS_PASSWORD = os.getenv("ORACLE_PASSWORD", "L3N1")
ORACLE_SYS_MODE     = os.getenv("ORACLE_MODE",     "SYSDBA")

# Profils applicatifs (utilisés par DatabaseConnection et l'UI)
ORACLE_USERS = {
    "1": {"label": "admin",       "username": "admin_dataX",       "password": "L3N1"},
    "2": {"label": "utilisateur", "username": "utilisateur_dataX", "password": "U_L3N1"},
    "3": {"label": "management",  "username": "management_dataX",  "password": "M_L3N1"},
}

# ── Configuration Ollama ──────────────────────────────────────────────────────

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL",    "llama3.1:8b")

# ── Configuration collecte de données ────────────────────────────────────────

DATA_OUTPUT_DIR             = os.getenv("DATA_OUTPUT_DIR",            "data/")
COLLECTION_INTERVAL_SECONDS = int(os.getenv("COLLECTION_INTERVAL_SECONDS", "60"))
TOP_N_QUERIES               = int(os.getenv("TOP_N_QUERIES",              "20"))

# ── Injection des constantes dans DatabaseConnection ─────────────────────────
# Permet de surcharger les valeurs codées en dur dans la classe sans modifier
# le fichier source.

from datax.db.DatabaseConnection import DatabaseConnection

DatabaseConnection.HOST         = ORACLE_HOST
DatabaseConnection.PORT         = ORACLE_PORT
DatabaseConnection.SERVICE_NAME = ORACLE_SERVICE

# ── Fix Qt platform plugin (macOS) ───────────────────────────────────────────
try:
    import PyQt6
    _qt_plugins = os.path.join(os.path.dirname(PyQt6.__file__), "Qt6", "plugins", "platforms")
    os.environ.setdefault("QT_QPA_PLATFORM_PLUGIN_PATH", _qt_plugins)
except ImportError:
    pass

# ── Lancement de l'interface ──────────────────────────────────────────────────

if __name__ == "__main__":
    import runpy
    launcher_path = os.path.join(os.path.dirname(__file__), "src", "datax", "ui", "launcher.py")
    ui_dir = os.path.join(os.path.dirname(__file__), "src", "datax", "ui")
    sys.path.insert(0, ui_dir)
    runpy.run_path(launcher_path, run_name="__main__")
