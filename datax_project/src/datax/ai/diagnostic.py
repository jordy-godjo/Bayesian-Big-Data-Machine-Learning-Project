#!/usr/bin/env python3
"""
-----------------------------

03/04/2026

Membre qui travaille dessus : Belharrat Mohamed

Que fait le code ?
Orchestration collecte Oracle + analyse IA — récupère les snapshots de performance
et les envoie à Ollama pour générer un diagnostic en langage naturel.

Changement par rapport à la version précédente : /

-----------------------------
"""
"""
diagnostic.py — Orchestration collecte Oracle + analyse IA Ollama pour DataX L3N1.

API publique :
    diagnostic(mode="run", last_n=1)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from datax.data.collector import run_once, run_loop
from datax.ai.analyzer import analyze


def diagnostic(mode: str = "run", last_n: int = 1):
    """
    Orchestre la collecte Oracle et l'analyse IA Ollama.

    Args:
        mode   : "collect_once" | "collect_loop" | "analyze" | "run"
                 - collect_once : une seule collecte, sauvegarde le snapshot
                 - collect_loop : collecte répétée (intervalle défini dans .env)
                 - analyze      : analyse les N derniers snapshots existants
                 - run          : collecte unique puis analyse immédiatement
        last_n : Nombre de snapshots à analyser (utilisé par "analyze" et "run").
    """
    if mode == "collect_once":
        run_once()
    elif mode == "collect_loop":
        run_loop()
    elif mode == "analyze":
        analyze(last_n)
    elif mode == "run":
        run_once()
        analyze(last_n)
    else:
        print(
            f"[ERREUR] Mode inconnu : '{mode}'. "
            "Valeurs valides : collect_once, collect_loop, analyze, run.",
            file=sys.stderr,
        )
