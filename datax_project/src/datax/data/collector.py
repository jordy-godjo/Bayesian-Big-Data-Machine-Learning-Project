#!/usr/bin/env python3
"""
collector.py — Collecte des statistiques de performance Oracle pour DataX L3N1.

Connexion en mode SYSDBA via oracledb (thin mode).
Config chargée depuis .env à la racine du projet.

API publique :
    collect_snapshot() -> dict       collecte complète, retourne le snapshot
    save_snapshot(snapshot) -> Path  sauvegarde en JSON horodaté dans data/
    run_once()                       collecte + sauvegarde
    run_loop()                       collecte répétée selon COLLECTION_INTERVAL_SECONDS
"""

import json
import sys
import time
from datetime import datetime
from pathlib import Path

import oracledb
from dotenv import load_dotenv
import os

# ── Chargement de la config ────────────────────────────────────────────────────
_ROOT = Path(__file__).resolve().parent.parent.parent.parent  # datax_project/
load_dotenv(_ROOT / ".env")

ORACLE_HOST      = os.getenv("ORACLE_HOST", "localhost")
ORACLE_PORT      = int(os.getenv("ORACLE_PORT", "1521"))
ORACLE_SERVICE   = os.getenv("ORACLE_SERVICE", "FREEPDB1")
ORACLE_USER      = os.getenv("ORACLE_USER", "sys")
ORACLE_PASSWORD  = os.getenv("ORACLE_PASSWORD", "")
ORACLE_MODE      = os.getenv("ORACLE_MODE", "SYSDBA")

DATA_OUTPUT_DIR          = Path(os.getenv("DATA_OUTPUT_DIR", "data/"))
COLLECTION_INTERVAL_SEC  = int(os.getenv("COLLECTION_INTERVAL_SECONDS", "60"))
TOP_N_QUERIES            = int(os.getenv("TOP_N_QUERIES", "20"))

if not DATA_OUTPUT_DIR.is_absolute():
    DATA_OUTPUT_DIR = _ROOT / DATA_OUTPUT_DIR

# ── Requêtes Oracle ────────────────────────────────────────────────────────────

_SQL_TOP_SQL = f"""
SELECT sql_id,
       SUBSTR(sql_text, 1, 200)  AS sql_text,
       elapsed_time,
       cpu_time,
       executions,
       buffer_gets,
       disk_reads,
       rows_processed
FROM   (
    SELECT sql_id, sql_text, elapsed_time, cpu_time,
           executions, buffer_gets, disk_reads, rows_processed
    FROM   v$sql
    WHERE  executions > 0
    ORDER  BY elapsed_time DESC
    FETCH  FIRST {TOP_N_QUERIES} ROWS ONLY
)
"""

_SQL_ACTIVE_SESSIONS = """
SELECT sid, serial#, username, status, machine, program, state, wait_class
FROM   v$session
WHERE  type = 'USER'
  AND  status = 'ACTIVE'
"""

_SQL_SYSSTAT = """
SELECT name, value
FROM   v$sysstat
WHERE  name IN (
    'parse count (total)',
    'parse count (hard)',
    'execute count',
    'user commits',
    'user rollbacks',
    'physical reads',
    'physical writes',
    'db block gets',
    'consistent gets',
    'redo size'
)
"""

_SQL_LOCKS = """
SELECT l.sid,
       l.type,
       l.lmode,
       l.request,
       l.block,
       s.username,
       s.machine,
       s.program
FROM   v$lock    l
JOIN   v$session s ON s.sid = l.sid
WHERE  l.block > 0
   OR  l.request > 0
"""

_SQL_SEGMENT_STATS = """
SELECT owner, object_name, object_type, statistic_name, value
FROM   v$segment_statistics
WHERE  value > 0
  AND  statistic_name IN ('logical reads', 'physical reads', 'physical writes', 'row lock waits')
ORDER  BY value DESC
FETCH  FIRST 30 ROWS ONLY
"""


# ── Connexion ─────────────────────────────────────────────────────────────────

def _connect() -> oracledb.Connection:
    """Ouvre une connexion Oracle (thin mode)."""
    dsn  = f"{ORACLE_HOST}:{ORACLE_PORT}/{ORACLE_SERVICE}"
    mode = oracledb.AUTH_MODE_SYSDBA if ORACLE_MODE.upper() == "SYSDBA" else oracledb.AUTH_MODE_DEFAULT
    return oracledb.connect(user=ORACLE_USER, password=ORACLE_PASSWORD, dsn=dsn, mode=mode)


def _fetch(cursor: oracledb.Cursor, sql: str) -> list:
    """Exécute une requête et retourne une liste de dicts."""
    try:
        cursor.execute(sql)
        cols = [d[0].lower() for d in cursor.description]
        rows = []
        for row in cursor.fetchall():
            record = {}
            for col, val in zip(cols, row):
                if hasattr(val, "read"):
                    val = val.read()
                record[col] = val
            rows.append(record)
        return rows
    except oracledb.DatabaseError as exc:
        (err,) = exc.args
        print(f"  [WARN] Requête ignorée ({err.message.strip()})", file=sys.stderr)
        return []


# ── API publique ───────────────────────────────────────────────────────────────

def collect_snapshot() -> dict:
    """
    Effectue une collecte complète des vues V$ et retourne le snapshot.

    Returns:
        Dict avec les clés : timestamp, top_sql, active_sessions,
        system_stats, locks, segment_stats.

    Raises:
        SystemExit : Si la connexion Oracle est impossible.
    """
    try:
        conn = _connect()
    except oracledb.DatabaseError as exc:
        (err,) = exc.args
        print(f"[ERREUR] Connexion Oracle impossible : {err.message.strip()}", file=sys.stderr)
        sys.exit(1)

    snapshot = {"timestamp": datetime.now().isoformat()}

    with conn:
        with conn.cursor() as cur:
            print("  Collecte V$SQL …")
            snapshot["top_sql"] = _fetch(cur, _SQL_TOP_SQL)

            print("  Collecte V$SESSION …")
            snapshot["active_sessions"] = _fetch(cur, _SQL_ACTIVE_SESSIONS)

            print("  Collecte V$SYSSTAT …")
            snapshot["system_stats"] = _fetch(cur, _SQL_SYSSTAT)

            print("  Collecte V$LOCK …")
            snapshot["locks"] = _fetch(cur, _SQL_LOCKS)

            print("  Collecte V$SEGMENT_STATISTICS …")
            snapshot["segment_stats"] = _fetch(cur, _SQL_SEGMENT_STATS)

    return snapshot


def save_snapshot(snapshot: dict) -> Path:
    """
    Sérialise le snapshot en JSON horodaté dans DATA_OUTPUT_DIR.

    Returns:
        Chemin du fichier créé.
    """
    DATA_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = DATA_OUTPUT_DIR / f"snapshot_{ts}.json"

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=2, default=str)

    return out_path


def run_once():
    """Collecte unique + sauvegarde."""
    print(f"[DataX Collector] Connexion à {ORACLE_USER}@{ORACLE_HOST}:{ORACLE_PORT}/{ORACLE_SERVICE} ...")
    snapshot = collect_snapshot()
    out_path = save_snapshot(snapshot)
    print(f"[OK] Snapshot sauvegardé : {out_path}")


def run_loop():
    """Collecte répétée toutes les COLLECTION_INTERVAL_SEC secondes."""
    print(f"[DataX Collector] Mode loop — intervalle {COLLECTION_INTERVAL_SEC}s. Ctrl+C pour arrêter.")
    while True:
        run_once()
        print(f"  Prochain snapshot dans {COLLECTION_INTERVAL_SEC}s …\n")
        time.sleep(COLLECTION_INTERVAL_SEC)
