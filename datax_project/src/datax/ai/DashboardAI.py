#!/usr/bin/env python3
"""
-----------------------------

03/04/2026

Membre qui travaille dessus : Belharrat Mohamed

Que fait le code ?
Tableau de bord du module IA — suit les métriques de traduction NL → SQL
(taux de succès, statuts, historique des échanges).

Changement par rapport à la version précédente : /

-----------------------------
"""
"""
DashboardAI.py — Tableau de bord du module IA DataX.

Suit les métriques de traduction NL → SQL :
  - Taux de succès / blocage / erreur
  - Opérations SQL les plus générées
  - Temps de réponse Ollama
  - Requêtes bloquées et raisons

Usage :
    dash = DashboardAI()
    dash.record(result)          # après chaque ctrl.ask()
    print(dash.format_report())
"""

import time
from dataclasses import dataclass, field
from collections import Counter


@dataclass
class AIQueryRecord:
    """Enregistrement d'un échange NL → SQL."""
    timestamp:     float
    nl_input:      str
    sql_output:    str
    status:        str    # 'ok' | 'blocked' | 'invalid' | 'error'
    error_reason:  str
    operation:     str    # 'SELECT' | 'INSERT' | … | ''
    elapsed_sec:   float  # durée de la traduction (Ollama + inspection)


class DashboardAI:
    """
    Tableau de bord des métriques IA (traduction NL → SQL).

    Indépendant de toute connexion Oracle — fonctionne pour tous les rôles.
    """

    def __init__(self):
        self._records: list[AIQueryRecord] = []

    # ─────────────────────────────────────────────────────────────────────────
    #  Enregistrement
    # ─────────────────────────────────────────────────────────────────────────

    def record(self, result: dict, elapsed_sec: float = 0.0):
        """Enregistre le résultat d'un appel ctrl.ask().

        Args:
            result      : Dict retourné par AIModuleController.ask().
            elapsed_sec : Durée mesurée côté appelant (secondes).
        """
        insp      = result.get("inspection", {})
        operation = insp.get("rbac", {}).get("operation", "")

        self._records.append(AIQueryRecord(
            timestamp    = time.time(),
            nl_input     = result.get("input", ""),
            sql_output   = result.get("sql", ""),
            status       = result.get("status", "error"),
            error_reason = insp.get("error_reason", ""),
            operation    = operation,
            elapsed_sec  = elapsed_sec,
        ))

    # ─────────────────────────────────────────────────────────────────────────
    #  Métriques calculées
    # ─────────────────────────────────────────────────────────────────────────

    @property
    def total(self) -> int:
        return len(self._records)

    @property
    def ok_count(self) -> int:
        return sum(1 for r in self._records if r.status == "ok")

    @property
    def blocked_count(self) -> int:
        return sum(1 for r in self._records if r.status == "blocked")

    @property
    def invalid_count(self) -> int:
        return sum(1 for r in self._records if r.status == "invalid")

    @property
    def error_count(self) -> int:
        return sum(1 for r in self._records if r.status == "error")

    @property
    def success_rate(self) -> float:
        return round(self.ok_count / self.total * 100, 1) if self.total else 0.0

    @property
    def avg_elapsed_sec(self) -> float:
        times = [r.elapsed_sec for r in self._records if r.elapsed_sec > 0]
        return round(sum(times) / len(times), 2) if times else 0.0

    def top_operations(self, n: int = 5) -> list:
        """Opérations SQL les plus fréquentes."""
        ops = [r.operation for r in self._records if r.operation]
        return Counter(ops).most_common(n)

    def top_block_reasons(self, n: int = 5) -> list:
        """Raisons de blocage les plus fréquentes."""
        reasons = [r.error_reason for r in self._records
                   if r.status in ("blocked", "invalid") and r.error_reason]
        return Counter(reasons).most_common(n)

    def recent(self, n: int = 10) -> list:
        """Retourne les n derniers enregistrements."""
        return list(reversed(self._records[-n:]))

    def slowest(self, n: int = 5) -> list:
        """Retourne les n traductions les plus lentes."""
        return sorted(self._records, key=lambda r: r.elapsed_sec, reverse=True)[:n]

    # ─────────────────────────────────────────────────────────────────────────
    #  Formatage console
    # ─────────────────────────────────────────────────────────────────────────

    def format_report(self) -> str:
        lines = ["=== DASHBOARD IA — Traduction NL → SQL ===", ""]

        lines.append(f"  Requêtes totales    : {self.total}")
        lines.append(f"  Succès              : {self.ok_count}  ({self.success_rate} %)")
        lines.append(f"  Bloquées (RBAC)     : {self.blocked_count}")
        lines.append(f"  Invalides (syntaxe) : {self.invalid_count}")
        lines.append(f"  Erreurs Ollama      : {self.error_count}")
        lines.append(f"  Temps moyen Ollama  : {self.avg_elapsed_sec} s")
        lines.append("")

        ops = self.top_operations()
        if ops:
            lines.append("  Opérations SQL générées :")
            for op, cnt in ops:
                lines.append(f"    {op:<12} × {cnt}")
            lines.append("")

        blocks = self.top_block_reasons()
        if blocks:
            lines.append("  Principales raisons de blocage :")
            for reason, cnt in blocks:
                lines.append(f"    [{cnt}×] {reason[:70]}")
            lines.append("")

        slow = self.slowest()
        if slow:
            lines.append("  Traductions les plus lentes :")
            for r in slow:
                lines.append(
                    f"    {r.elapsed_sec:.2f}s  [{r.status}]  "
                    f"{r.nl_input[:50]}"
                )

        return "\n".join(lines)

    def reset(self):
        """Efface tous les enregistrements."""
        self._records.clear()

    def __repr__(self):
        return (
            f"<DashboardAI total={self.total} "
            f"ok={self.ok_count} blocked={self.blocked_count}>"
        )
