#!/usr/bin/env python3
"""
-----------------------------

03/04/2026

Membre qui travaille dessus : Belharrat Mohamed

Que fait le code ?
Initialisation du service Ollama et gestion des sessions utilisateur persistantes (JSON).

Changement par rapport à la version précédente :
Nouveau module — vérifie/démarre le serveur Ollama, préchauffe le modèle avec num_ctx
pour éviter le cold start, et gère le chargement/sauvegarde des historiques de
conversation par utilisateur.

-----------------------------
"""
"""
OllamaInitializer.py — Initialisation du service Ollama et gestion des sessions persistantes.

Responsabilités :
  1. Vérifier que le serveur Ollama est actif ; le démarrer si nécessaire.
  2. Préchauffer le modèle avec num_ctx pour éviter le cold start.
  3. Charger/sauvegarder la session JSON persistante d'un utilisateur.

Structure JSON de session (data/sessions/<username>.json) :
  {
    "username": "admin_dataX",
    "last_updated": "2026-04-03T14:32:00",
    "messages": [
      {"role": "user",      "content": "..."},
      {"role": "assistant", "content": "..."}
    ]
  }
  Le message système n'est PAS sauvegardé — il est reconstruit à chaque login
  depuis le schéma Oracle courant.
"""

import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path

import ollama

from dotenv import load_dotenv as _load_dotenv
_load_dotenv(Path(__file__).resolve().parents[4] / ".env", override=False)

_SESSIONS_DIR = Path(os.getenv("DATA_OUTPUT_DIR", "data")) / "sessions"
_BASE_URL     = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
_NUM_CTX      = int(os.getenv("OLLAMA_NUM_CTX",      "4096"))
_TEMPERATURE  = float(os.getenv("OLLAMA_TEMPERATURE", "0.2"))
_NUM_PREDICT  = int(os.getenv("OLLAMA_NUM_PREDICT",   "256"))
_NUM_BATCH    = int(os.getenv("OLLAMA_NUM_BATCH",     "512"))


# ─────────────────────────────────────────────────────────────────────────────
#  Point d'entrée principal
# ─────────────────────────────────────────────────────────────────────────────

def init_ollama(
    model:    str  = None,
    base_url: str  = None,
    num_ctx:  int  = None,
) -> bool:
    """
    S'assure que le serveur Ollama est prêt et préchauffe le modèle en mémoire.

    Args:
        model    : Modèle à prechauffer (défaut : OLLAMA_MODEL ou 'llama3.1:8b').
        base_url : URL du serveur Ollama (défaut : OLLAMA_BASE_URL).
        num_ctx  : Taille de la fenêtre de contexte (défaut : OLLAMA_NUM_CTX).

    Returns:
        True si le service est opérationnel, False sinon.
    """
    model    = model    or os.getenv("OLLAMA_MODEL", "llama3.1:8b")
    base_url = base_url or _BASE_URL
    num_ctx  = num_ctx  or _NUM_CTX

    client = ollama.Client(host=base_url)

    # 1. Vérifier que le serveur répond
    if not _ping(client):
        print("  [Ollama] Serveur non détecté — tentative de démarrage...")
        if not _start_server(client):
            print("  [Ollama] Impossible de démarrer le serveur Ollama.")
            return False
        print("  [Ollama] Serveur démarré.")

    # 2. Vérifier que le modèle est disponible localement
    try:
        available = [m.model for m in client.list().models]
        if model not in available:
            print(f"  [Ollama] Modèle '{model}' absent. Disponibles : {available}")
            return False
    except Exception as exc:
        print(f"  [Ollama] Impossible de lister les modèles : {exc}")
        return False

    # 3. Préchauffage — charge le modèle en VRAM avec le bon num_ctx
    try:
        print(f"  [Ollama] Préchauffage '{model}' (num_ctx={num_ctx})...", end=" ", flush=True)
        client.chat(
            model=model,
            messages=[{"role": "user", "content": "ping"}],
            options={"num_ctx": num_ctx, "num_predict": 1},
        )
        print("OK")
    except Exception as exc:
        # Non bloquant : le modèle sera chargé à la première vraie requête
        print(f"avertissement : {exc}")

    return True


# ─────────────────────────────────────────────────────────────────────────────
#  Gestion des sessions utilisateur
# ─────────────────────────────────────────────────────────────────────────────

def load_user_session(username: str, system_prompt: str) -> list:
    """
    Charge l'historique JSON d'un utilisateur et reconstruit le tableau de messages
    complet prêt pour ollama.chat().

    Le message système est toujours en position 0, reconstruit depuis le schéma
    Oracle courant (les droits peuvent avoir changé depuis la dernière session).

    Args:
        username      : Nom d'utilisateur Oracle (ex. 'admin_dataX').
        system_prompt : Prompt système fraîchement généré par SchemaPromptBuilder.

    Returns:
        [{"role": "system", ...}, {"role": "user", ...}, {"role": "assistant", ...}, ...]
    """
    _SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    session_file = _SESSIONS_DIR / f"{username}.json"

    history = []
    if session_file.exists():
        try:
            with open(session_file, encoding="utf-8") as f:
                data    = json.load(f)
                history = data.get("messages", [])
        except (json.JSONDecodeError, OSError):
            history = []  # session corrompue → repart de zéro

    return [{"role": "system", "content": system_prompt}] + history


def save_user_session(username: str, messages: list) -> None:
    """
    Persiste l'historique de la session sur disque (sans le message système).

    Args:
        username : Nom d'utilisateur Oracle.
        messages : Tableau de messages complet (system inclus ou non).
    """
    _SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    session_file = _SESSIONS_DIR / f"{username}.json"

    history = [m for m in messages if m.get("role") != "system"]

    payload = {
        "username":     username,
        "last_updated": datetime.now().isoformat(timespec="seconds"),
        "messages":     history,
    }
    with open(session_file, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


# ─────────────────────────────────────────────────────────────────────────────
#  Helpers privés
# ─────────────────────────────────────────────────────────────────────────────

def _ping(client: ollama.Client) -> bool:
    try:
        client.list()
        return True
    except Exception:
        return False


def _start_server(client: ollama.Client, timeout: int = 10) -> bool:
    """Lance `ollama serve` en arrière-plan et attend qu'il réponde."""
    try:
        subprocess.Popen(
            ["ollama", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        return False  # ollama CLI introuvable dans le PATH

    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(1)
        if _ping(client):
            return True
    return False
