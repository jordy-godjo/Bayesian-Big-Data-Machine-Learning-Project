#!/usr/bin/env python3
"""
-----------------------------

03/04/2026

Membre qui travaille dessus : Belharrat Mohamed

Que fait le code ?
Agent de diagnostic Oracle — interroge les vues v$ et génère des rapports
de performance accessibles uniquement aux rôles admin et management.

Changement par rapport à la version précédente : /

-----------------------------
"""
"""
DiagnosticAgent.py — Diagnostic Oracle via les vues de performance.

Accessible uniquement aux rôles role_admin et role_management.
Interroge v$session, v$sql, v$sysstat, v$process et v$lock pour
donner un état de santé de la base de données.
"""


class DiagnosticAgent:
    """
    Agent de diagnostic Oracle basé sur les vues de performance (v$).

    Nécessite une connexion DatabaseConnection avec le rôle role_admin
    ou role_management (les seuls rôles ayant accès aux vues v$).

    Usage :
        agent = DiagnosticAgent(db)
        report = agent.full_report()
    """

    _AUTHORIZED_ROLES = frozenset({"role_admin", "role_management"})

    def __init__(self, db):
        """
        Args:
            db : Instance de DatabaseConnection déjà connectée.

        Raises:
            PermissionError : Si le rôle de l'utilisateur n'est pas autorisé.
        """
        if db.get_role() not in self._AUTHORIZED_ROLES:
            raise PermissionError(
                f"Le rôle '{db.get_role()}' n'a pas accès aux vues de performance Oracle. "
                "Rôles autorisés : role_admin, role_management."
            )
        self._db = db

    # ─────────────────────────────────────────────────────────────────────────
    #  Métriques individuelles
    # ─────────────────────────────────────────────────────────────────────────

    def active_sessions(self) -> list:
        """Retourne les sessions actives (v$session).

        Returns:
            Liste de dicts {sid, serial#, username, status, program, sql_id}.
        """
        sql = (
            "SELECT sid, serial#, username, status, program, sql_id "
            "FROM v$session "
            "WHERE type = 'USER' "
            "ORDER BY status, username"
        )
        return self._db.execute(sql)

    def top_sql(self, limit: int = 10) -> list:
        """Retourne les requêtes SQL les plus coûteuses en mémoire (v$sql).

        Args:
            limit : Nombre de requêtes à retourner.

        Returns:
            Liste de dicts {sql_id, executions, elapsed_time, cpu_time, sql_text}.
        """
        sql = (
            f"SELECT sql_id, executions, elapsed_time, cpu_time, "
            f"SUBSTR(sql_text, 1, 120) AS sql_text "
            f"FROM v$sql "
            f"WHERE executions > 0 "
            f"ORDER BY elapsed_time DESC "
            f"FETCH FIRST {int(limit)} ROWS ONLY"
        )
        return self._db.execute(sql)

    def system_stats(self) -> list:
        """Retourne quelques statistiques système clés (v$sysstat).

        Returns:
            Liste de dicts {name, value} pour les métriques I/O et parse.
        """
        sql = (
            "SELECT name, value "
            "FROM v$sysstat "
            "WHERE name IN ("
            "  'physical reads', 'physical writes', "
            "  'parse count (total)', 'parse count (hard)', "
            "  'execute count', 'user commits', 'user rollbacks'"
            ") "
            "ORDER BY name"
        )
        return self._db.execute(sql)

    def active_locks(self) -> list:
        """Retourne les verrous actifs (v$lock).

        Returns:
            Liste de dicts {sid, type, id1, id2, lmode, request, block}.
        """
        sql = (
            "SELECT sid, type, id1, id2, lmode, request, block "
            "FROM v$lock "
            "WHERE block = 1 OR request > 0 "
            "ORDER BY block DESC, sid"
        )
        return self._db.execute(sql)

    def process_count(self) -> int:
        """Retourne le nombre de processus serveur Oracle actifs (v$process).

        Returns:
            Nombre entier de processus.
        """
        rows = self._db.execute("SELECT COUNT(*) AS cnt FROM v$process")
        return rows[0]["CNT"] if rows else 0

    # ─────────────────────────────────────────────────────────────────────────
    #  Rapport complet
    # ─────────────────────────────────────────────────────────────────────────

    def full_report(self) -> dict:
        """Consolide toutes les métriques en un seul rapport.

        Returns:
            {
              'active_sessions' : list,
              'top_sql'         : list,
              'system_stats'    : list,
              'active_locks'    : list,
              'process_count'   : int,
            }
        """
        return {
            "active_sessions": self.active_sessions(),
            "top_sql"        : self.top_sql(),
            "system_stats"   : self.system_stats(),
            "active_locks"   : self.active_locks(),
            "process_count"  : self.process_count(),
        }

    def summary(self) -> str:
        """Retourne un résumé lisible du rapport de diagnostic.

        Returns:
            Chaîne multi-lignes affichable dans la console ou l'UI.
        """
        report = self.full_report()
        lines  = ["=== DIAGNOSTIC ORACLE ===", ""]

        lines.append(f"Processus Oracle actifs : {report['process_count']}")
        lines.append(f"Sessions utilisateur    : {len(report['active_sessions'])}")
        lines.append(f"Verrous bloquants       : {len(report['active_locks'])}")
        lines.append("")

        if report["active_locks"]:
            lines.append("⚠  Verrous actifs détectés :")
            for lock in report["active_locks"]:
                lines.append(f"   SID={lock['SID']} type={lock['TYPE']} block={lock['BLOCK']}")
            lines.append("")

        lines.append("Top 5 requêtes les plus lentes :")
        for row in report["top_sql"][:5]:
            elapsed_ms = row.get("ELAPSED_TIME", 0) // 1000
            lines.append(
                f"  [{row.get('SQL_ID', '?')}] "
                f"exec={row.get('EXECUTIONS', 0)} "
                f"elapsed={elapsed_ms} ms — "
                f"{str(row.get('SQL_TEXT', ''))[:80]}"
            )

        lines.append("")
        lines.append("Statistiques système :")
        for stat in report["system_stats"]:
            lines.append(f"  {stat.get('NAME', '?'):<40} {stat.get('VALUE', 0)}")

        return "\n".join(lines)

    def __repr__(self):
        return f"<DiagnosticAgent user='{self._db.username}' role='{self._db.get_role()}'>"
