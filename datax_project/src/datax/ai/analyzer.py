#!/usr/bin/env python3
"""
-----------------------------

03/04/2026

Membre qui travaille dessus : Belharrat Mohamed

Que fait le code ?
Analyse IA des snapshots Oracle — lit les fichiers JSON de data/, calcule des
métriques dérivées et les soumet à Ollama pour une analyse en langage naturel.

Changement par rapport à la version précédente : /

-----------------------------
"""
"""
analyzer.py — Analyse IA des snapshots Oracle via Ollama pour DataX L3N1.

Lit les derniers snapshots JSON dans data/, calcule des métriques dérivées,
construit un prompt structuré et l'envoie à Ollama pour obtenir des recommandations.

API publique :
    analyze(last_n=1)    charge les N derniers snapshots, envoie à Ollama, sauvegarde le rapport
"""

import json
import sys
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv
import os

# ── Chargement de la config ────────────────────────────────────────────────────
_ROOT = Path(__file__).resolve().parent.parent.parent.parent  # datax_project/
load_dotenv(_ROOT / ".env")

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
DATA_OUTPUT_DIR = Path(os.getenv("DATA_OUTPUT_DIR", "data/"))

if not DATA_OUTPUT_DIR.is_absolute():
    DATA_OUTPUT_DIR = _ROOT / DATA_OUTPUT_DIR


# ── Chargement des snapshots ───────────────────────────────────────────────────

def load_snapshots(n: int) -> list[dict]:
    """
    Charge les N derniers fichiers snapshot_*.json du dossier data/.

    Raises:
        SystemExit : Si aucun snapshot n'est disponible.
    """
    files = sorted(DATA_OUTPUT_DIR.glob("snapshot_*.json"))
    if not files:
        print(f"[ERREUR] Aucun snapshot trouvé dans {DATA_OUTPUT_DIR}", file=sys.stderr)
        sys.exit(1)

    selected = files[-n:]
    snapshots = []
    for f in selected:
        with open(f, encoding="utf-8") as fh:
            snapshots.append(json.load(fh))
        print(f"  Snapshot chargé : {f.name}")
    return snapshots


# ── Métriques dérivées ─────────────────────────────────────────────────────────

def compute_metrics(snapshot: dict) -> dict:
    """Calcule les métriques dérivées à partir d'un snapshot."""
    top_sql = snapshot.get("top_sql", [])

    def avg_elapsed(q):
        return (q.get("elapsed_time") or 0) / (q.get("executions") or 1)

    def disk_ratio(q):
        return (q.get("disk_reads") or 0) / (q.get("buffer_gets") or 1)

    slow_queries = [
        {
            "sql_id":         q.get("sql_id"),
            "sql_text":       q.get("sql_text", "")[:120],
            "avg_elapsed_us": round(avg_elapsed(q)),
            "executions":     q.get("executions"),
        }
        for q in sorted(top_sql, key=avg_elapsed, reverse=True)[:5]
    ]

    high_disk = [
        {
            "sql_id":      q.get("sql_id"),
            "sql_text":    q.get("sql_text", "")[:120],
            "disk_ratio":  round(disk_ratio(q), 4),
            "disk_reads":  q.get("disk_reads"),
            "buffer_gets": q.get("buffer_gets"),
        }
        for q in sorted(top_sql, key=disk_ratio, reverse=True)
        if disk_ratio(q) > 0.1
    ][:5]

    buf_values = sorted(q.get("buffer_gets") or 0 for q in top_sql)
    threshold  = buf_values[len(buf_values) // 2] if buf_values else 0

    no_index = [
        {
            "sql_id":      q.get("sql_id"),
            "sql_text":    q.get("sql_text", "")[:120],
            "buffer_gets": q.get("buffer_gets"),
            "disk_reads":  q.get("disk_reads"),
        }
        for q in top_sql
        if (q.get("buffer_gets") or 0) >= threshold and (q.get("disk_reads") or 0) > 0
    ][:5]

    locks = [
        {
            "sid":      l.get("sid"),
            "type":     l.get("type"),
            "username": l.get("username"),
            "machine":  l.get("machine"),
            "blocking": (l.get("block") or 0) > 0,
        }
        for l in snapshot.get("locks", [])
    ]

    return {
        "slow_queries":    slow_queries,
        "high_disk_ratio": high_disk,
        "no_index_hint":   no_index,
        "locks_detected":  locks,
    }


# ── Construction du prompt ─────────────────────────────────────────────────────

def build_prompt(snapshots: list[dict], metrics_list: list[dict]) -> str:
    """Construit le prompt structuré en français pour Ollama."""
    lines = [
        "Tu es un expert DBA Oracle. Analyse les statistiques suivantes et fournis",
        "des recommandations concrètes appelées \"Quick Wins\".\n",
    ]

    for i, (snap, _) in enumerate(zip(snapshots, metrics_list), start=1):
        lines.append(f"=== SNAPSHOT {i}/{len(snapshots)} — {snap.get('timestamp', 'N/A')} ===")
        lines.append(f"Sessions actives : {len(snap.get('active_sessions', []))}")
        sysstat = {s["name"]: s["value"] for s in snap.get("system_stats", [])}
        if sysstat:
            lines.append("Statistiques système :")
            for k, v in sysstat.items():
                lines.append(f"  {k} = {v}")
        lines.append("")

    lines.append("=== MÉTRIQUES CALCULÉES ===\n")
    m = metrics_list[-1]

    lines.append("Top 5 requêtes les plus lentes (par exécution) :")
    for q in m["slow_queries"]:
        lines.append(f"  sql_id={q['sql_id']} | avg_elapsed={q['avg_elapsed_us']} µs | executions={q['executions']}")
        lines.append(f"    SQL: {q['sql_text']}")

    lines.append("\nRequêtes avec fort ratio physical/logical reads :")
    for q in m["high_disk_ratio"]:
        lines.append(f"  sql_id={q['sql_id']} | ratio={q['disk_ratio']} | disk={q['disk_reads']} | buffer={q['buffer_gets']}")
        lines.append(f"    SQL: {q['sql_text']}")

    lines.append("\nRequêtes potentiellement sans index :")
    for q in m["no_index_hint"]:
        lines.append(f"  sql_id={q['sql_id']} | buffer={q['buffer_gets']} | disk={q['disk_reads']}")
        lines.append(f"    SQL: {q['sql_text']}")

    lines.append("")
    if m["locks_detected"]:
        lines.append(f"Locks détectés ({len(m['locks_detected'])}) :")
        for lock in m["locks_detected"]:
            lines.append(f"  SID={lock['sid']} | type={lock['type']} | user={lock['username']} | blocking={lock['blocking']}")
    else:
        lines.append("Locks détectés : aucun")

    lines += [
        "",
        "Fournis :",
        "1. Les 3 Quick Wins les plus prioritaires (avec explication et action SQL si applicable)",
        "2. Une évaluation globale de la santé de la base (score /10)",
        "3. Les causes probables des ralentissements identifiés",
    ]

    return "\n".join(lines)


# ── Appel Ollama ───────────────────────────────────────────────────────────────

def call_ollama(prompt: str) -> str:
    """Envoie le prompt à Ollama en streaming et retourne la réponse complète."""
    url     = f"{OLLAMA_BASE_URL}/api/generate"
    payload = {"model": OLLAMA_MODEL, "prompt": prompt, "stream": True}

    try:
        response = requests.post(url, json=payload, stream=True, timeout=120)
        response.raise_for_status()
    except requests.exceptions.ConnectionError:
        print(f"\n[ERREUR] Ollama inaccessible à {OLLAMA_BASE_URL}. Vérifiez qu'Ollama est démarré.", file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.HTTPError as exc:
        print(f"\n[ERREUR] Ollama a retourné une erreur HTTP : {exc}", file=sys.stderr)
        sys.exit(1)

    full_response = []
    print("\n" + "─" * 60)
    print(f"[Ollama — {OLLAMA_MODEL}]")
    print("─" * 60)

    for raw_line in response.iter_lines():
        if not raw_line:
            continue
        try:
            chunk = json.loads(raw_line)
        except json.JSONDecodeError:
            continue
        token = chunk.get("response", "")
        print(token, end="", flush=True)
        full_response.append(token)
        if chunk.get("done"):
            break

    print("\n" + "─" * 60)
    return "".join(full_response)


def save_report(prompt: str, response: str) -> Path:
    """Sauvegarde le rapport complet en Markdown dans data/."""
    DATA_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = DATA_OUTPUT_DIR / f"report_{ts}.md"

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f"# Rapport DataX — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write(f"**Modèle :** {OLLAMA_MODEL}\n\n")
        f.write("## Prompt envoyé\n\n```\n")
        f.write(prompt)
        f.write("\n```\n\n")
        f.write("## Recommandations IA\n\n")
        f.write(response)

    return out_path


# ── API publique ───────────────────────────────────────────────────────────────

def analyze(last_n: int = 1):
    """
    Charge les N derniers snapshots, calcule les métriques, interroge Ollama
    et sauvegarde le rapport Markdown.

    Args:
        last_n : Nombre de snapshots à analyser (défaut : 1).
    """
    print(f"[DataX Analyzer] Chargement des {last_n} dernier(s) snapshot(s) …")
    snapshots    = load_snapshots(last_n)
    metrics_list = [compute_metrics(s) for s in snapshots]

    print("[DataX Analyzer] Construction du prompt …")
    prompt = build_prompt(snapshots, metrics_list)

    print("[DataX Analyzer] Envoi à Ollama …")
    response = call_ollama(prompt)

    out_path = save_report(prompt, response)
    print(f"\n[OK] Rapport sauvegardé : {out_path}")
