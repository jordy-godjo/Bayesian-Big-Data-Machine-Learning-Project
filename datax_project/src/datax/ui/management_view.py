"""
DataX — Vue Management
PyQt6 — Utilise les composants partagés + Navbar
Sections : Chat IA, Vue d'ensemble, Alertes, Performance, Ressources, Intelligence IA
Toutes les données sont chargées dynamiquement (Oracle + Ollama).
"""

import sys
import os
import datetime
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QMessageBox, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QFrame, QScrollArea, QSizePolicy, QPushButton,
    QProgressBar, QStackedWidget
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QBrush

from components.styles import BASE_QSS
from components.topbar import Topbar
from components.statusbar import AppStatusBar
from components.navbar import Navbar
from components.cards import make_kpi_card, make_section_title, make_separator
from components.chat import ChatSection


# ─────────────────────────────────────────────
#  Worker — Vue d'ensemble (stats générales)
# ─────────────────────────────────────────────
class MgmtStatsWorker(QThread):
    result = pyqtSignal(dict)

    def __init__(self, db_conn):
        super().__init__()
        self.db_conn = db_conn

    def run(self):
        data = {}
        try:
            rows = self.db_conn.execute(
                "SELECT COUNT(*) AS cnt FROM v$session WHERE type='USER'"
            )
            data["active_sessions"] = int(rows[0].get("CNT", 0)) if rows else 0
        except Exception:
            data["active_sessions"] = None

        try:
            rows = self.db_conn.execute("SELECT COUNT(*) AS cnt FROM v$process")
            data["processes"] = int(rows[0].get("CNT", 0)) if rows else None
        except Exception:
            data["processes"] = None

        try:
            rows = self.db_conn.execute(
                "SELECT COUNT(*) AS cnt FROM v$lock WHERE block=1"
            )
            data["locks"] = int(rows[0].get("CNT", 0)) if rows else 0
        except Exception:
            data["locks"] = None

        try:
            rows = self.db_conn.execute(
                "SELECT COUNT(*) AS cnt FROM all_tables WHERE owner='ADMIN_DATAX'"
            )
            data["table_count"] = int(rows[0].get("CNT", 0)) if rows else len(self.db_conn.schema)
        except Exception:
            data["table_count"] = len(self.db_conn.schema)

        self.result.emit(data)


# ─────────────────────────────────────────────
#  Worker — Alertes Oracle
# ─────────────────────────────────────────────
class MgmtAlertsWorker(QThread):
    result = pyqtSignal(list)

    def __init__(self, db_conn):
        super().__init__()
        self.db_conn = db_conn

    def run(self):
        alerts = []
        now = datetime.datetime.now().strftime("%H:%M")

        # Verrous bloquants
        try:
            rows = self.db_conn.execute(
                "SELECT COUNT(*) cnt FROM v$lock WHERE block=1"
            )
            count = int(rows[0].get("CNT", 0)) if rows else 0
            if count > 0:
                alerts.append({
                    "type": "AlertDanger", "color": "#EF4444",
                    "title": f"▲ {count} verrou(s) bloquant(s) actif(s)",
                    "desc": "Des sessions Oracle se bloquent mutuellement. "
                            "Vérifiez les transactions longues en cours.",
                    "time": now,
                })
        except Exception:
            pass

        # Sessions actives depuis plus d'1 minute
        try:
            rows = self.db_conn.execute(
                "SELECT COUNT(*) cnt FROM v$session "
                "WHERE status='ACTIVE' AND type='USER' AND last_call_et > 60"
            )
            count = int(rows[0].get("CNT", 0)) if rows else 0
            if count > 0:
                alerts.append({
                    "type": "AlertWarning", "color": "#F59E0B",
                    "title": f"⚠ {count} session(s) active(s) depuis plus d'1 minute",
                    "desc": "Des sessions utilisateur sont actives depuis plus de 60 secondes "
                            "sans retourner de résultat.",
                    "time": now,
                })
        except Exception:
            pass

        # Sessions en attente non-Idle (classe d'attente la plus fréquente)
        try:
            rows = self.db_conn.execute(
                "SELECT wait_class, COUNT(*) cnt FROM v$session "
                "WHERE wait_class NOT IN ('Idle', 'Other') AND type='USER' "
                "GROUP BY wait_class ORDER BY 2 DESC FETCH FIRST 1 ROWS ONLY"
            )
            if rows:
                wclass = rows[0].get("WAIT_CLASS", "")
                wcnt = int(rows[0].get("CNT", 0))
                if wcnt > 0:
                    alerts.append({
                        "type": "AlertInfo", "color": "#0EA5C9",
                        "title": f"◆ {wcnt} session(s) en attente — classe : {wclass}",
                        "desc": f"Des sessions attendent des ressources de type « {wclass} ». "
                                f"Surveillance recommandée.",
                        "time": now,
                    })
        except Exception:
            pass

        # Nombre de sessions élevé (> 20)
        try:
            rows = self.db_conn.execute(
                "SELECT COUNT(*) cnt FROM v$session WHERE type='USER'"
            )
            sess = int(rows[0].get("CNT", 0)) if rows else 0
            if sess > 20:
                alerts.append({
                    "type": "AlertWarning", "color": "#8B5CF6",
                    "title": f"⚠ {sess} sessions utilisateur connectées simultanément",
                    "desc": "Nombre élevé de connexions simultanées. Surveiller la charge système.",
                    "time": now,
                })
        except Exception:
            pass

        if not alerts:
            alerts.append({
                "type": "AlertSuccess", "color": "#10B981",
                "title": "✓ Système stable — aucune alerte détectée",
                "desc": "Aucun verrou bloquant, requête longue ou contention détectés.",
                "time": now,
            })

        self.result.emit(alerts)


# ─────────────────────────────────────────────
#  Worker — Performance (7 jours, v$sql + v$sysstat)
# ─────────────────────────────────────────────
class MgmtPerformanceWorker(QThread):
    result = pyqtSignal(dict)

    def __init__(self, db_conn):
        super().__init__()
        self.db_conn = db_conn

    def run(self):
        data = {"days": [], "values": [], "raw_counts": [], "hit_ratio": None}

        # Buffer cache hit ratio depuis v$sysstat
        try:
            rows = self.db_conn.execute(
                "SELECT ROUND(100 * (1 - phys / NULLIF(logic, 0)), 1) AS hit_ratio "
                "FROM (SELECT "
                "  SUM(CASE WHEN name='physical reads' THEN value END) phys, "
                "  SUM(CASE WHEN name='db block gets' THEN value "
                "       WHEN name='consistent gets' THEN value ELSE 0 END) logic "
                "FROM v$sysstat "
                "WHERE name IN ('physical reads','db block gets','consistent gets'))"
            )
            if rows and rows[0].get("HIT_RATIO") is not None:
                data["hit_ratio"] = float(rows[0]["HIT_RATIO"])
        except Exception:
            pass

        # Activité SQL par jour sur 7 jours (v$sql.last_active_time)
        try:
            rows = self.db_conn.execute(
                "SELECT TRUNC(last_active_time) AS day_dt, COUNT(*) AS cnt "
                "FROM v$sql "
                "WHERE last_active_time >= SYSDATE - 7 AND last_active_time IS NOT NULL "
                "GROUP BY TRUNC(last_active_time) ORDER BY 1"
            )
            day_map = {}
            for row in rows:
                dt = row.get("DAY_DT")
                if hasattr(dt, "date"):
                    dt = dt.date()
                elif isinstance(dt, str):
                    try:
                        dt = datetime.datetime.strptime(str(dt)[:10], "%Y-%m-%d").date()
                    except Exception:
                        continue
                if dt:
                    day_map[dt] = int(row.get("CNT", 0))

            today = datetime.date.today()
            abbrs = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
            days_out, counts_out = [], []
            for i in range(6, -1, -1):
                d = today - datetime.timedelta(days=i)
                days_out.append(abbrs[d.weekday()])
                counts_out.append(day_map.get(d, 0))

            max_c = max(counts_out) if any(counts_out) else 1
            pct_vals = [round(100 * c / max(max_c, 1)) for c in counts_out]

            data["days"] = days_out
            data["values"] = pct_vals
            data["raw_counts"] = counts_out
        except Exception:
            pass

        self.result.emit(data)


# ─────────────────────────────────────────────
#  Worker — Ressources système Oracle
# ─────────────────────────────────────────────
class MgmtResourcesWorker(QThread):
    result = pyqtSignal(dict)

    def __init__(self, db_conn):
        super().__init__()
        self.db_conn = db_conn

    def run(self):
        data = {}

        # CPU % via v$osstat (BUSY_TIME / (BUSY_TIME + IDLE_TIME))
        try:
            rows = self.db_conn.execute(
                "SELECT ROUND(100 * busy / NULLIF(busy + idle, 0)) cpu_pct "
                "FROM (SELECT "
                "  SUM(CASE WHEN stat_name='BUSY_TIME' THEN value END) busy, "
                "  SUM(CASE WHEN stat_name='IDLE_TIME' THEN value END) idle "
                "FROM v$osstat WHERE stat_name IN ('BUSY_TIME','IDLE_TIME'))"
            )
            if rows and rows[0].get("CPU_PCT") is not None:
                pct = int(rows[0]["CPU_PCT"])
                data["cpu_pct"]    = pct
                data["cpu_detail"] = f"{pct}% utilisé"
        except Exception:
            pass

        # SGA (RAM) via v$sgainfo
        try:
            rows = self.db_conn.execute(
                "SELECT "
                "  ROUND(100 * (total - free) / NULLIF(total, 0)) ram_pct, "
                "  ROUND(total / 1073741824.0, 2) total_gb, "
                "  ROUND(free  / 1073741824.0, 2) free_gb "
                "FROM (SELECT "
                "  SUM(CASE WHEN name='Free SGA Memory Available' THEN bytes END) free, "
                "  SUM(bytes) total "
                "FROM v$sgainfo)"
            )
            if rows:
                r = rows[0]
                pct      = int(r.get("RAM_PCT") or 0)
                total_gb = float(r.get("TOTAL_GB") or 0)
                free_gb  = float(r.get("FREE_GB") or 0)
                used_gb  = round(total_gb - free_gb, 2)
                data["ram_pct"]    = pct
                data["ram_detail"] = f"{used_gb} Go / {total_gb} Go"
        except Exception:
            pass

        # Connexions : sessions actives vs paramètre sessions
        try:
            sess_rows = self.db_conn.execute(
                "SELECT COUNT(*) cnt FROM v$session WHERE type='USER'"
            )
            max_rows = self.db_conn.execute(
                "SELECT value FROM v$parameter WHERE name='sessions'"
            )
            sessions = int(sess_rows[0].get("CNT", 0)) if sess_rows else 0
            max_sess = int(max_rows[0].get("VALUE", 1)) if max_rows else 1
            data["conn_pct"]    = round(100 * sessions / max(max_sess, 1))
            data["conn_detail"] = f"{sessions} / {max_sess} sessions"
        except Exception:
            pass

        # I/O Attente : % du temps d'attente total dû à User I/O (v$system_event)
        try:
            rows = self.db_conn.execute(
                "SELECT ROUND(100 * io_wt / NULLIF(total_wt, 0)) io_pct "
                "FROM (SELECT "
                "  SUM(CASE WHEN wait_class='User I/O' THEN time_waited END) io_wt, "
                "  SUM(time_waited) total_wt "
                "FROM v$system_event WHERE wait_class != 'Idle')"
            )
            if rows and rows[0].get("IO_PCT") is not None:
                pct = int(rows[0]["IO_PCT"])
                data["io_pct"]    = pct
                data["io_detail"] = f"{pct}% des attentes BD"
        except Exception:
            pass

        self.result.emit(data)


# ─────────────────────────────────────────────
#  Worker — Statut Ollama
# ─────────────────────────────────────────────
class MgmtAIWorker(QThread):
    result = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self._base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self._model    = os.getenv("OLLAMA_MODEL",    "llama3.1:8b")

    def run(self):
        data = {"status": "offline", "model": "N/A"}
        try:
            import ollama
            client = ollama.Client(host=self._base_url)
            models_resp = client.list()
            model_list = [m.model for m in models_resp.models]
            data["status"] = "online"
            if self._model in model_list:
                data["model"] = self._model
            elif model_list:
                data["model"] = model_list[0]
            else:
                data["model"] = "Aucun modèle"
        except Exception:
            data["status"] = "offline"
        self.result.emit(data)


# ─────────────────────────────────────────────
#  SECTION 1 — Vue d'ensemble
# ─────────────────────────────────────────────
class MgmtDashboardSection(QWidget):
    def __init__(self, db_conn=None):
        super().__init__()
        self.db_conn = db_conn
        lay = QVBoxLayout(self); lay.setContentsMargins(28, 24, 28, 24); lay.setSpacing(20)
        lay.addWidget(make_section_title("ÉTAT DU SYSTÈME", "#F59E0B"))

        top_row = QHBoxLayout(); top_row.setSpacing(14)

        health_card = QFrame(); health_card.setObjectName("HealthCard")
        hc_lay = QVBoxLayout(health_card); hc_lay.setContentsMargins(20, 18, 20, 18); hc_lay.setSpacing(6)
        hc_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        score_row = QHBoxLayout(); score_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._score_val = QLabel("…"); self._score_val.setObjectName("HealthScore")
        score_row.addWidget(self._score_val)
        score_max = QLabel("/100"); score_max.setObjectName("HealthMax")
        score_max.setAlignment(Qt.AlignmentFlag.AlignBottom); score_row.addWidget(score_max)
        hc_lay.addLayout(score_row)

        score_lbl = QLabel("Score de santé global"); score_lbl.setObjectName("KpiLabel")
        score_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); hc_lay.addWidget(score_lbl)

        self._score_status = QLabel("● Chargement…"); self._score_status.setObjectName("HealthText")
        self._score_status.setAlignment(Qt.AlignmentFlag.AlignCenter); hc_lay.addWidget(self._score_status)

        self._health_bar = QProgressBar(); self._health_bar.setValue(0); self._health_bar.setTextVisible(False)
        self._health_bar.setFixedHeight(8)
        self._health_bar.setStyleSheet(
            "QProgressBar { background-color: #0D2137; border: none; border-radius: 4px; }"
            "QProgressBar::chunk { background-color: #10B981; border-radius: 4px; }"
        )
        hc_lay.addWidget(self._health_bar); hc_lay.addSpacing(4)
        last24 = QLabel("Données en temps réel"); last24.setObjectName("KpiSub"); hc_lay.addWidget(last24)

        health_card.setFixedWidth(200); top_row.addWidget(health_card)

        kpi_defaults = [
            ("…", "Sessions actives",  "#8B5CF6", None, True, "v$session"),
            ("…", "Tables accessibles","#0EA5C9", None, True, "Schéma admin_dataX"),
            ("…", "Verrous bloquants", "#EF4444", None, False,"v$lock"),
            ("…", "Connexions / max",  "#F59E0B", None, True, "v$process"),
        ]
        self._kpi_widgets = {}
        for val, lbl, col, delta, pos, sub in kpi_defaults:
            card = make_kpi_card(val, lbl, col, delta, sub, pos)
            top_row.addWidget(card)
            for child in card.findChildren(QLabel):
                if child.text() == val:
                    self._kpi_widgets[lbl] = child
                    break

        lay.addLayout(top_row)

        # ── Ressources système ────────────────────────────────────────────────
        lay.addWidget(make_separator())
        lay.addWidget(make_section_title("RESSOURCES SYSTÈME", "#F59E0B"))

        res_row = QHBoxLayout(); res_row.setSpacing(14)

        resource_specs = [
            ("CPU",         "#F59E0B", "v$osstat"),
            ("SGA (RAM)",   "#0EA5C9", "v$sgainfo"),
            ("Connexions",  "#8B5CF6", "v$session"),
            ("I/O Attente", "#10B981", "v$system_event"),
        ]
        self._res_bars    = {}
        self._res_pct_lbl = {}
        self._res_det_lbl = {}
        self._res_cols    = {}

        for name, col, source in resource_specs:
            self._res_cols[name] = col
            card = QFrame(); card.setObjectName("KpiCard")
            rc_lay = QVBoxLayout(card); rc_lay.setContentsMargins(16, 14, 16, 14); rc_lay.setSpacing(8)

            name_lbl = QLabel(name)
            name_lbl.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: bold;")
            rc_lay.addWidget(name_lbl)

            bar = QProgressBar(); bar.setValue(0); bar.setTextVisible(False); bar.setFixedHeight(10)
            bar.setStyleSheet(
                f"QProgressBar {{ background-color: #0D2137; border: none; border-radius: 5px; }}"
                f"QProgressBar::chunk {{ background-color: {col}; border-radius: 5px; }}"
            )
            rc_lay.addWidget(bar)

            detail_row = QHBoxLayout()
            pct_lbl = QLabel("…")
            pct_lbl.setStyleSheet(f"color: {col}; font-size: 18px; font-weight: bold;")
            detail_row.addWidget(pct_lbl); detail_row.addStretch()
            det_lbl = QLabel(source); det_lbl.setStyleSheet("color: #4A7A9B; font-size: 11px;")
            detail_row.addWidget(det_lbl); rc_lay.addLayout(detail_row)

            res_row.addWidget(card)
            self._res_bars[name]    = bar
            self._res_pct_lbl[name] = pct_lbl
            self._res_det_lbl[name] = det_lbl

        lay.addLayout(res_row)
        lay.addStretch()

        if db_conn:
            self._load()
        else:
            for name in self._res_pct_lbl:
                self._res_pct_lbl[name].setText("N/A")

    def refresh(self):
        if self.db_conn:
            self._load()

    def _load(self):
        self._worker = MgmtStatsWorker(self.db_conn)
        self._worker.result.connect(self._apply_stats)
        self._worker.start()
        self._res_worker = MgmtResourcesWorker(self.db_conn)
        self._res_worker.result.connect(self._apply_resources)
        self._res_worker.start()

    def _apply_stats(self, data: dict):
        sessions  = data.get("active_sessions")
        processes = data.get("processes")
        locks     = data.get("locks")
        tables    = data.get("table_count", len(self.db_conn.schema) if self.db_conn else 0)

        score = 100
        if locks is not None and locks > 0:
            score -= min(40, locks * 10)
        if sessions is not None and sessions > 20:
            score -= 10
        score = max(0, score)

        self._score_val.setText(str(score))
        self._health_bar.setValue(score)

        if score >= 80:
            status_txt, status_col = "● Bon état général", "#10B981"
        elif score >= 50:
            status_txt, status_col = "● Charge modérée", "#F59E0B"
        else:
            status_txt, status_col = "● Critique", "#EF4444"
        self._score_status.setText(status_txt)
        self._score_status.setStyleSheet(f"color: {status_col}; font-size: 12px;")

        sess_txt = str(sessions) if sessions is not None else "N/A"
        proc_txt = (f"{sessions}/{processes}"
                    if sessions is not None and processes is not None else "N/A")
        lock_txt = str(locks) if locks is not None else "N/A"

        for key, val in {
            "Sessions actives":   sess_txt,
            "Tables accessibles": str(tables),
            "Verrous bloquants":  lock_txt,
            "Connexions / max":   proc_txt,
        }.items():
            lbl = self._kpi_widgets.get(key)
            if lbl:
                lbl.setText(val)

    def _apply_resources(self, data: dict):
        metrics = [
            ("CPU",         data.get("cpu_pct"),  data.get("cpu_detail")),
            ("SGA (RAM)",   data.get("ram_pct"),  data.get("ram_detail")),
            ("Connexions",  data.get("conn_pct"), data.get("conn_detail")),
            ("I/O Attente", data.get("io_pct"),   data.get("io_detail")),
        ]
        for name, pct, detail in metrics:
            base_col = self._res_cols[name]
            bar      = self._res_bars[name]
            plbl     = self._res_pct_lbl[name]
            dlbl     = self._res_det_lbl[name]

            if pct is not None:
                warn_col = "#EF4444" if pct > 80 else base_col
                bar.setValue(pct)
                bar.setStyleSheet(
                    f"QProgressBar {{ background-color: #0D2137; border: none; border-radius: 5px; }}"
                    f"QProgressBar::chunk {{ background-color: {warn_col}; border-radius: 5px; }}"
                )
                plbl.setText(f"{pct}%")
                plbl.setStyleSheet(f"color: {warn_col}; font-size: 18px; font-weight: bold;")
            else:
                plbl.setText("N/A")
                plbl.setStyleSheet("color: #4A7A9B; font-size: 18px; font-weight: bold;")

            if detail:
                dlbl.setText(detail)


# ─────────────────────────────────────────────
#  SECTION 2 — Alertes
# ─────────────────────────────────────────────
class MgmtAlertsSection(QWidget):
    def __init__(self, db_conn=None):
        super().__init__()
        self.db_conn = db_conn
        lay = QVBoxLayout(self); lay.setContentsMargins(28, 24, 28, 24); lay.setSpacing(16)
        lay.addWidget(make_section_title("ALERTES & ACTIVITÉ RÉCENTE", "#F59E0B"))

        tb = QHBoxLayout()
        self._last_update_lbl = QLabel("Chargement…")
        self._last_update_lbl.setStyleSheet("color: #4A7A9B; font-size: 11px;")
        tb.addWidget(self._last_update_lbl); tb.addStretch()
        refresh_btn = QPushButton("↻ Rafraîchir"); refresh_btn.setObjectName("BtnGhost")
        refresh_btn.clicked.connect(self.refresh)
        tb.addWidget(refresh_btn)
        lay.addLayout(tb)

        self._alerts_container = QFrame()
        self._alerts_layout = QVBoxLayout(self._alerts_container)
        self._alerts_layout.setContentsMargins(0, 0, 0, 0); self._alerts_layout.setSpacing(10)
        lay.addWidget(self._alerts_container)

        lay.addStretch()

        if db_conn:
            self._load()
        else:
            self._show_no_db()

    def refresh(self):
        if self.db_conn:
            self._load()

    def _load(self):
        self._worker = MgmtAlertsWorker(self.db_conn)
        self._worker.result.connect(self._apply_alerts)
        self._worker.start()

    def _clear_alerts(self):
        while self._alerts_layout.count():
            item = self._alerts_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _show_no_db(self):
        lbl = QLabel("Aucune connexion Oracle active.")
        lbl.setStyleSheet("color: #3D566E; font-size: 13px;")
        self._alerts_layout.addWidget(lbl)

    def _apply_alerts(self, alerts: list):
        self._clear_alerts()
        now_str = datetime.datetime.now().strftime("%H:%M:%S")
        self._last_update_lbl.setText(f"Dernière actualisation : {now_str}")

        for alert in alerts:
            obj      = alert.get("type",  "AlertInfo")
            col      = alert.get("color", "#0EA5C9")
            title    = alert.get("title", "")
            desc     = alert.get("desc",  "")
            time_str = alert.get("time",  "")

            card = QFrame(); card.setObjectName(obj)
            ac_lay = QHBoxLayout(card); ac_lay.setContentsMargins(14, 12, 14, 12); ac_lay.setSpacing(12)

            text_col = QVBoxLayout(); text_col.setSpacing(3)
            t_lbl = QLabel(title)
            t_lbl.setStyleSheet(f"color: {col}; font-size: 13px; font-weight: bold;")
            text_col.addWidget(t_lbl)
            d_lbl = QLabel(desc); d_lbl.setStyleSheet("color: #94A3B8; font-size: 12px;")
            d_lbl.setWordWrap(True); text_col.addWidget(d_lbl)
            ac_lay.addLayout(text_col, stretch=1)

            time_lbl = QLabel(time_str)
            time_lbl.setStyleSheet("color: #3D566E; font-size: 11px;")
            time_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            time_lbl.setFixedWidth(90); ac_lay.addWidget(time_lbl)

            self._alerts_layout.addWidget(card)


# ─────────────────────────────────────────────
#  SECTION 3 — Performance (7 jours)
# ─────────────────────────────────────────────
class MgmtPerformanceSection(QWidget):
    def __init__(self, db_conn=None):
        super().__init__()
        self.db_conn = db_conn
        lay = QVBoxLayout(self); lay.setContentsMargins(28, 24, 28, 24); lay.setSpacing(20)
        lay.addWidget(make_section_title("HISTORIQUE DE PERFORMANCE — 7 DERNIERS JOURS", "#F59E0B"))

        perf_card = QFrame(); perf_card.setObjectName("HealthCard")
        self._pc_lay = QVBoxLayout(perf_card)
        self._pc_lay.setContentsMargins(20, 16, 20, 16); self._pc_lay.setSpacing(12)
        perf_card.setFixedHeight(240); lay.addWidget(perf_card)

        # État initial
        self._loading_lbl = QLabel("Chargement des données Oracle…")
        self._loading_lbl.setStyleSheet("color: #4A7A9B; font-size: 12px;")
        self._loading_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pc_lay.addWidget(self._loading_lbl)

        note = QLabel("Activité SQL par jour · source : v$sql · normalisée à 100% du pic hebdomadaire")
        note.setStyleSheet("color: #3D566E; font-size: 10px;")
        note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(note)

        lay.addStretch()

        if db_conn:
            self._load()
        else:
            self._loading_lbl.setText("Aucune connexion Oracle active.")

    def refresh(self):
        if self.db_conn:
            self._load()

    def _load(self):
        self._worker = MgmtPerformanceWorker(self.db_conn)
        self._worker.result.connect(self._apply_data)
        self._worker.start()

    def _apply_data(self, data: dict):
        # Reconstruire entièrement le contenu de la carte
        while self._pc_lay.count():
            item = self._pc_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        days      = data.get("days", [])
        values    = data.get("values", [])
        counts    = data.get("raw_counts", [])
        hit_ratio = data.get("hit_ratio")

        if not days:
            no_data = QLabel("Aucune donnée d'activité disponible (v$sql).")
            no_data.setStyleSheet("color: #4A7A9B; font-size: 12px;")
            no_data.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._pc_lay.addWidget(no_data)
        else:
            # Graphique en barres
            chart_container = QWidget()
            days_row = QHBoxLayout(chart_container); days_row.setSpacing(0)

            for d, v, c in zip(days, values, counts):
                col_lay = QVBoxLayout(); col_lay.setSpacing(2)
                col_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

                bar_color = "#10B981" if v >= 75 else ("#F59E0B" if v >= 40 else "#EF4444")
                bar_h = max(8, int(v * 0.72))

                count_lbl = QLabel(str(c))
                count_lbl.setStyleSheet(
                    f"color: {bar_color}; font-size: 9px; font-weight: bold;"
                )
                count_lbl.setAlignment(Qt.AlignmentFlag.AlignHCenter)

                bar = QFrame(); bar.setObjectName("PerfBar")
                bar.setFixedSize(32, bar_h)
                bar.setStyleSheet(f"background-color: {bar_color}; border-radius: 4px;")

                day_lbl = QLabel(d); day_lbl.setStyleSheet("color: #4A7A9B; font-size: 11px;")
                day_lbl.setAlignment(Qt.AlignmentFlag.AlignHCenter)

                col_lay.addStretch()
                col_lay.addWidget(count_lbl)
                col_lay.addWidget(bar, alignment=Qt.AlignmentFlag.AlignHCenter)
                col_lay.addWidget(day_lbl)
                days_row.addLayout(col_lay)

            self._pc_lay.addWidget(chart_container)

            # Résumé
            if counts and any(counts):
                max_idx = counts.index(max(counts))
                min_idx = counts.index(min(counts))
                summary = (
                    f"Total 7j : {sum(counts)} requêtes  ·  "
                    f"Pic : {days[max_idx]} ({counts[max_idx]})  ·  "
                    f"Creux : {days[min_idx]} ({counts[min_idx]})"
                )
                sum_lbl = QLabel(summary)
                sum_lbl.setStyleSheet("color: #4A7A9B; font-size: 11px;")
                sum_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self._pc_lay.addWidget(sum_lbl)

        # Buffer cache hit ratio
        if hit_ratio is not None:
            col = "#10B981" if hit_ratio >= 90 else ("#F59E0B" if hit_ratio >= 70 else "#EF4444")
            cache_lbl = QLabel(f"Buffer cache hit ratio : {hit_ratio}%")
            cache_lbl.setStyleSheet(f"color: {col}; font-size: 12px; font-weight: bold;")
            cache_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._pc_lay.addWidget(cache_lbl)
        else:
            cache_lbl = QLabel("Buffer cache hit ratio : N/A (v$sysstat inaccessible)")
            cache_lbl.setStyleSheet("color: #4A7A9B; font-size: 11px;")
            cache_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._pc_lay.addWidget(cache_lbl)


# ─────────────────────────────────────────────
#  SECTION 4 — Intelligence Artificielle
# ─────────────────────────────────────────────
class MgmtAISection(QWidget):
    def __init__(self):
        super().__init__()
        self._total_queries = 0
        self._success_count = 0
        self._total_ms      = 0

        lay = QVBoxLayout(self); lay.setContentsMargins(28, 24, 28, 24); lay.setSpacing(20)
        lay.addWidget(make_section_title("INTELLIGENCE ARTIFICIELLE", "#F59E0B"))

        ai_row = QHBoxLayout(); ai_row.setSpacing(14)

        kpi_specs = [
            ("status",   "…", "Statut Ollama",       "#10B981", "Service IA"),
            ("model",    "…", "Modèle actif",         "#F59E0B", "Ollama"),
            ("success",  "—", "Taux succès NL→SQL",   "#0EA5C9", "Session courante"),
            ("latency",  "—", "Temps réponse moyen",  "#8B5CF6", "Session courante"),
        ]
        self._kpi_vals = {}
        for key, val, lbl, col, sub in kpi_specs:
            card = make_kpi_card(val, lbl, col, None, sub, True)
            ai_row.addWidget(card)
            for child in card.findChildren(QLabel):
                if child.text() == val:
                    self._kpi_vals[key] = child
                    break

        lay.addLayout(ai_row)
        lay.addStretch()

        self._load_ollama()

    def refresh(self):
        self._load_ollama()

    def _load_ollama(self):
        self._worker = MgmtAIWorker()
        self._worker.result.connect(self._apply_ollama)
        self._worker.start()

    def _apply_ollama(self, data: dict):
        status = data.get("status", "offline")
        model  = data.get("model", "N/A")

        status_lbl = self._kpi_vals.get("status")
        model_lbl  = self._kpi_vals.get("model")

        if status_lbl:
            if status == "online":
                status_lbl.setText("● En ligne")
                status_lbl.setStyleSheet("color: #10B981; font-size: 20px; font-weight: bold;")
            else:
                status_lbl.setText("● Hors ligne")
                status_lbl.setStyleSheet("color: #EF4444; font-size: 20px; font-weight: bold;")

        if model_lbl:
            model_lbl.setText(model)

    def update_session_stats(self, success: bool, duration_ms: int):
        """Appelé par ManagementView à chaque requête IA complétée."""
        self._total_queries += 1
        if success:
            self._success_count += 1
            self._total_ms += duration_ms
        self._update_session_display()

    def _update_session_display(self):
        success_lbl = self._kpi_vals.get("success")
        latency_lbl = self._kpi_vals.get("latency")

        if success_lbl:
            if self._total_queries > 0:
                rate = round(100 * self._success_count / self._total_queries)
                success_lbl.setText(f"{rate}%")
            else:
                success_lbl.setText("—")

        if latency_lbl:
            if self._success_count > 0:
                avg_ms = round(self._total_ms / self._success_count)
                latency_lbl.setText(f"{avg_ms}ms")
            else:
                latency_lbl.setText("—")


# ─────────────────────────────────────────────
#  FENÊTRE PRINCIPALE — Vue Management
# ─────────────────────────────────────────────
class ManagementView(QMainWindow):

    def __init__(self, username: str = "Manager", db_conn=None, on_logout=None):
        super().__init__()
        self.username = username
        self.db_conn = db_conn
        self.on_logout = on_logout

        self.setWindowTitle("DataX — Vue Management")
        self.setMinimumSize(1050, 680)
        self.resize(1200, 780)
        self.setStyleSheet(BASE_QSS)
        self._build_ui()

        # Rafraîchissement toutes les 30s
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_all)
        self._timer.start(30000)

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)

        nb_tables = len(self.db_conn.schema) if self.db_conn else 0
        topbar = Topbar(
            subtitle="Vue Management — Lecture seule",
            username=self.username,
            accent_color="#D97706",
            badge_color="#D97706",
            indicators=[
                ("● Oracle connecté" if self.db_conn else "● Déconnecté",
                 "#10B981" if self.db_conn else "#EF4444"),
                (f"Tables : {nb_tables}", "#94A3B8"),
            ]
        )
        root.addWidget(topbar)

        body = QHBoxLayout(); body.setContentsMargins(0, 0, 0, 0); body.setSpacing(0)

        nav_items = [
            ("💬  Chat IA", 0),
            ("📊  Vue d'ensemble", 1),
            ("🔔  Alertes", 2),
            ("📈  Performance", 3),
            ("🤖  Intelligence IA", 4),
        ]
        self.navbar = Navbar(nav_items, accent_color="#D97706")
        self.navbar.section_changed.connect(self._switch)
        self.navbar.logout_requested.connect(self._do_logout)
        body.addWidget(self.navbar)

        self.status_bar = AppStatusBar(
            "Données en temps réel · Actualisation automatique toutes les 30s",
            "Vue Management · Lecture seule · DataX v1.0"
        )

        self.stack = QStackedWidget()

        mgmt_tables = list(self.db_conn.schema.keys()) if self.db_conn else []

        # Index 0 — Chat IA
        self._chat_section = ChatSection(
            username=self.username,
            accessible_tables=mgmt_tables,
            status_bar=self.status_bar,
            db_conn=self.db_conn,
        )
        self.stack.addWidget(self._chat_section)

        # Index 1-4 — Sections dynamiques
        self._dashboard_sec = MgmtDashboardSection(db_conn=self.db_conn)
        self._alerts_sec    = MgmtAlertsSection(db_conn=self.db_conn)
        self._perf_sec      = MgmtPerformanceSection(db_conn=self.db_conn)
        self._ai_sec        = MgmtAISection()

        for sec in [self._dashboard_sec, self._alerts_sec, self._perf_sec,
                    self._ai_sec]:
            scroll = QScrollArea(); scroll.setWidgetResizable(True)
            scroll.setWidget(sec)
            self.stack.addWidget(scroll)

        # Connexion stats IA depuis le chat
        self._chat_section.query_completed.connect(self._ai_sec.update_session_stats)

        body.addWidget(self.stack)
        root.addLayout(body, stretch=1)
        root.addWidget(self.status_bar)

    def _switch(self, idx):
        self.stack.setCurrentIndex(idx)
        labels = ["Chat IA", "Vue d'ensemble", "Alertes", "Performance", "Intelligence IA"]
        self.status_bar.set_text(f"Section active : {labels[idx]}")

    def _refresh_all(self):
        now = datetime.datetime.now().strftime("%H:%M:%S")
        self._dashboard_sec.refresh()
        self._alerts_sec.refresh()
        self._perf_sec.refresh()
        self._ai_sec.refresh()
        self.status_bar.set_text(
            f"Données actualisées à {now} · Prochaine actualisation dans 30s"
        )

    def _do_logout(self):
        reply = QMessageBox.question(self, "Déconnexion", "Fermer la session ?",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        if reply == QMessageBox.StandardButton.Yes:
            self.hide()
            if self.on_logout:
                self.on_logout()


# ─────────────────────────────────────────────
#  Point d'entrée
# ─────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = ManagementView(username="Manager — Lecture seule")
    window.show()
    sys.exit(app.exec())
