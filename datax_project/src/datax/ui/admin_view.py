"""
DataX — Vue Administrateur
PyQt6 — Utilise les composants partagés
Sections : Dashboard, Console SQL, Quick Wins, Gestionnaire IA, Gestion Users, Chat NL→SQL
"""

import sys
import datetime
from PyQt6.QtWidgets import (
    QApplication, QWidget, QMainWindow, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QFrame, QScrollArea,
    QStackedWidget, QTextEdit, QListWidget, QListWidgetItem,
    QTableWidget, QTableWidgetItem, QHeaderView, QSplitter,
    QDialog, QFormLayout, QComboBox, QMessageBox, QSizePolicy, QProgressBar
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QColor

from components.styles import BASE_QSS, get_status_color, get_status_name
from components.topbar import Topbar
from components.statusbar import AppStatusBar
from components.navbar import Navbar
from components.barChart import ExecutionBarChart
from components.cards import make_card, section_header
from components.gauge import DashGauge
from components.sparkline import Sparkline
from components.ai_worker import AIWorker
from components.chat import ChatSection

class SQLWorker(QThread):
    result = pyqtSignal(list, float)
    error = pyqtSignal(str)

    def __init__(self, db_conn, sql):
        super().__init__()
        self.db_conn = db_conn
        self.sql = sql

    def run(self):
        import time
        start_time = time.time()
        try:
            if not self.db_conn:
                raise Exception("Aucune connexion Oracle fournie.")
            res = self.db_conn.execute(self.sql)
            elapsed = time.time() - start_time
            self.result.emit(res, elapsed)
        except Exception as e:
            self.error.emit(str(e))


# ─────────────────────────────────────────────
#  SECTION 1 — Dashboard performances
# ─────────────────────────────────────────────
class DashboardSection(QWidget):
    def __init__(self, db_conn=None):
        super().__init__()
        self.db_conn = db_conn

        # --- 1. CONFIGURATION DU SCROLL AREA (L'enveloppe) ---
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setStyleSheet("background: transparent;")

        # --- 2. LE CONTENEUR DE CONTENU (Ce qui va bouger) ---
        self.container = QWidget()
        # On applique ici ton layout d'origine
        lay = QVBoxLayout(self.container)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(20)

        # --- 3. TON CODE D'ORIGINE (Injecté dans 'lay') ---
        lay.addWidget(section_header("Tableau de bord des performances", "Métriques Oracle en temps réel — base IMDB"))

        # Ligne 1 : métriques Impact
        impact_label = QLabel("IMPACT METRICS");
        impact_label.setObjectName("CardTitle")
        lay.addWidget(impact_label)

        self.row1 = QHBoxLayout();
        self.row1.setSpacing(12)
        lay.addLayout(self.row1)

        # Ligne 2 : Root causes
        rc_label = QLabel("ROOT CAUSES");
        rc_label.setObjectName("CardTitle")
        lay.addWidget(rc_label)

        self.row2 = QHBoxLayout();
        self.row2.setSpacing(12)
        lay.addLayout(self.row2)

        # Tableau requêtes coûteuses
        lay.addWidget(section_header("Requêtes les plus coûteuses"))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["SQL_ID", "Elapsed (s)", "CPU (s)", "Exécutions", "Texte SQL"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(4, 300)
        self.table.setMinimumHeight(400)  # On lui donne de la place pour forcer le scroll
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        lay.addWidget(self.table)

        btn_row = QHBoxLayout();
        btn_row.addStretch()
        self.refresh = QPushButton("↻  Actualiser les métriques");
        self.refresh.setObjectName("BtnGhost")
        self.refresh.clicked.connect(self._refresh_real_data)
        btn_row.addWidget(self.refresh)
        lay.addLayout(btn_row)

        # --- 4. ASSEMBLAGE FINAL ---
        self.scroll_area.setWidget(self.container)
        self.main_layout.addWidget(self.scroll_area)

        # Historiques de métriques (initialisés à zéro, remplis par Oracle)
        self.phys_history = [0.0] * 60
        self.logi_history = [0.0] * 60
        self.exe_history  = [0]   * 40

        # Valeurs cumulatives Oracle précédentes (pour calcul des deltas)
        self._prev_sysstat: dict = {}
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_real_data)
        self._timer.start(10_000)

        if self.db_conn:
            pass

        self._refresh_real_data()

    def update_metrics_history(self, db_ctrl):
        """Alimente les historiques avec les vraies métriques Oracle (deltas cumulatifs v$sysstat)."""
        import json

        def safe_query(sql):
            res = db_ctrl.process_query(sql)
            if res.get("status") == "success":
                data = res.get("data", [])
                if isinstance(data, str):
                    try: data = json.loads(data)
                    except: return []
                if isinstance(data, dict): return data.get("results", [])
                if isinstance(data, list): return data
            return []

        # Lecture des compteurs cumulatifs Oracle
        rows = safe_query(
            "SELECT name, value FROM v$sysstat "
            "WHERE name IN ('physical reads', 'session logical reads', 'execute count')"
        )
        curr = {}
        for row in rows:
            name = row.get("NAME", "")
            val  = row.get("VALUE", 0)
            curr[name] = int(val) if val is not None else 0

        # Calcul des deltas par rapport au relevé précédent
        if self._prev_sysstat:
            new_phys = max(0, curr.get("physical reads",       0) - self._prev_sysstat.get("physical reads",       0))
            new_logi = max(0, curr.get("session logical reads", 0) - self._prev_sysstat.get("session logical reads", 0))
            new_exe  = max(0, curr.get("execute count",         0) - self._prev_sysstat.get("execute count",         0))
        else:
            # Premier appel : pas de delta disponible, on met 0
            new_phys, new_logi, new_exe = 0.0, 0.0, 0

        self._prev_sysstat = curr

        self.phys_history.append(float(new_phys))
        self.logi_history.append(float(new_logi))
        self.exe_history.append(new_exe)

        self.phys_history = self.phys_history[-60:]
        self.logi_history = self.logi_history[-60:]
        self.exe_history  = self.exe_history[-40:]

        print(f"📊 RÉEL Oracle : +Physical {new_phys} | +Logical {new_logi} | +Exec {new_exe}")

    def _refresh_real_data(self):
        from datax.db.DatabaseModuleController import DatabaseModuleController
        import json

        self.refresh.setText("Actualisation en cours...")
        self.refresh.setEnabled(False)

        cpu_ms, el_ms, phys_r, exe_cnt, act, proc, locks = 0, 0, 0, 0, 0, 50, 0
        logi_reads = 0
        top_sql = []

        if self.db_conn:
            db_ctrl = DatabaseModuleController(self.db_conn)

            # 1. On remplit l'historique REEL (Les 60 derniers points d'Oracle)
            self.update_metrics_history(db_ctrl)

            # 2. Fonction locale (inchangée, elle est très bien)
            def safe_query(sql):
                res = db_ctrl.process_query(sql)
                if res.get("status") == "success":
                    data = res.get("data", [])
                    if isinstance(data, str):
                        try:
                            data = json.loads(data)
                        except:
                            return []
                    if isinstance(data, dict): return data.get("results", [])
                    if isinstance(data, list): return data
                return []

            # 3. Extraction des compteurs instantanés
            tmp = safe_query("SELECT count(*) v FROM v$session WHERE type='USER'")
            if tmp: act = tmp[0].get("V", 0)

            tmp = safe_query("SELECT count(*) v FROM v$process")
            if tmp: proc = tmp[0].get("V", 50)

            # Note : On garde sysstat UNIQUEMENT pour les "Executions" (exe_cnt)
            # car les "Reads" sont maintenant gérés par l'historique
            sysstat = safe_query("SELECT name, value FROM v$sysstat WHERE name = 'execute count'")
            for row in sysstat:
                n, v = row.get("NAME"), row.get("VALUE", 0)
                if n == "execute count": exe_cnt = v

            tmp = safe_query("SELECT count(*) v FROM v$lock WHERE block=1")
            if tmp: locks = tmp[0].get("V", 0)

            # 4. Top SQL (Pour CPU et Elapsed)
            top_sql = safe_query("""
                SELECT sql_id, executions, elapsed_time, cpu_time, SUBSTR(sql_text, 1, 100) AS sql_text 
                FROM v$sqlstats 
                WHERE executions > 0 
                ORDER BY elapsed_time DESC FETCH FIRST 5 ROWS ONLY
            """)
            if top_sql:
                cpu_ms = sum(x.get("CPU_TIME", 0) for x in top_sql) // 1000
                el_ms = sum(x.get("ELAPSED_TIME", 0) for x in top_sql) // 1000


        # Si l'historique Oracle est vide, on utilise au moins la valeur actuelle
        # S'assure que les listes ne sont pas vides pour éviter un crash d'affichage
        if not self.phys_history: self.phys_history = [0.0]
        if not self.logi_history: self.logi_history = [0.0]

        # 2. Nettoyage et rendu
        for r in (self.row1, self.row2):
            while r.count():
                item = r.takeAt(0)
                if item.widget(): item.widget().deleteLater()

        #CPU TIME
        # --- 1. CALCULS ET COULEURS ---
        MAX_CPU_SCALE = 300000  # On ajuste à 300s
        cpu_percent = int(min((cpu_ms / MAX_CPU_SCALE) * 100, 100))

        # On utilise maintenant les fonctions centralisées pour garantir la cohérence
        g_color = get_status_color(cpu_percent)
        c_status = get_status_name(cpu_percent)

        # --- 2. CRÉATION DE LA CARTE ---
        # On affiche en secondes (cpu_ms/1000) pour que ce soit plus lisible
        cpu_card = make_card("CPU Time", f"{cpu_ms / 1000:.1f}s", "", c_status)

        # --- 3. CRÉATION DU CONTENEUR (Jauge + Texte % à droite) ---
        h_container = QWidget()
        h_container.setStyleSheet("background: transparent; border: none;")
        h_lay = QHBoxLayout(h_container)
        h_lay.setContentsMargins(0, 0, 0, 0)
        h_lay.setSpacing(10)  # Espace entre jauge et texte

        # La Jauge
        gauge_cpu = DashGauge()
        gauge_cpu.setValue(cpu_percent)
        gauge_cpu.setStyleSheet(f"""
            QProgressBar {{ border: none; background-color: #1E3448; border-radius: 4px; height: 8px; }}
            QProgressBar::chunk {{ background-color: {g_color}; border-radius: 4px; }}
        """)

        # Le Texte du pourcentage
        pct_label = QLabel(f"{cpu_percent}%")
        pct_label.setStyleSheet(f"color: {g_color}; font-weight: bold; font-size: 11px;")

        # On ajoute les deux au layout horizontal
        h_lay.addWidget(gauge_cpu, stretch=1)  # stretch=1 pour que la jauge prenne la place
        h_lay.addWidget(pct_label)

        # --- 4. INJECTION FINALE ---
        # On ajoute le bloc horizontal dans la carte
        cpu_card.layout().addWidget(h_container)
        self.row1.addWidget(cpu_card)

        #Carte ELAPSED TIME
        # --- 1. CALCULS ET COULEURS (ELAPSED) ---
        MAX_EL_SCALE = 600000  # Seuil à 10 minutes (600s)
        el_percent = int(min((el_ms / MAX_EL_SCALE) * 100, 100))

        # On choisit la couleur selon le pourcentage (Logique identique au CPU)
        ge_color = get_status_color(el_percent)
        ce_status = get_status_name(el_percent)
        # --- 2. CRÉATION DE LA CARTE ---
        # Affichage en secondes pour la clarté
        el_card = make_card("Elapsed Time", f"{el_ms / 1000:.1f}s", "", ce_status)

        # --- 3. CRÉATION DU CONTENEUR (Jauge + Texte % à droite) ---
        h_container_el = QWidget()
        # On force la transparence pour éviter le "fond bizarre"
        h_container_el.setStyleSheet("background: transparent; border: none;")

        h_lay_el = QHBoxLayout(h_container_el)
        h_lay_el.setContentsMargins(0, 0, 0, 0)
        h_lay_el.setSpacing(10)

        # La Jauge Elapsed
        gauge_el = DashGauge()
        gauge_el.setValue(el_percent)
        gauge_el.setStyleSheet(f"""
            QProgressBar {{ border: none; background-color: #1E3448; border-radius: 4px; height: 8px; }}
            QProgressBar::chunk {{ background-color: {ge_color}; border-radius: 4px; }}
        """)

        # Le Texte du pourcentage
        pct_label_el = QLabel(f"{el_percent}%")
        pct_label_el.setStyleSheet(f"color: {ge_color}; font-weight: bold; font-size: 11px;")

        # Assemblage horizontal
        h_lay_el.addWidget(gauge_el, stretch=1)
        h_lay_el.addWidget(pct_label_el)

        # --- 4. INJECTION FINALE ---
        el_card.layout().addWidget(h_container_el)
        self.row1.addWidget(el_card)


        #CONNEXIONS ACTIVES
        # --- CALCULS CONNEXIONS ---
        conn_pct = int(min((act / max(1, proc)) * 100, 100))
        conn_color = get_status_color(conn_pct)
        conn_status = get_status_name(conn_pct)

        # Création de la carte
        conn_card = make_card("Connexions actives", f"{act} / {proc}", "Charge sessions", conn_status)

        # Conteneur horizontal (Jauge + %)
        h_cont_conn = QWidget()
        h_cont_conn.setStyleSheet("background: transparent; border: none;")
        h_lay_conn = QHBoxLayout(h_cont_conn)
        h_lay_conn.setContentsMargins(0, 0, 0, 0)
        h_lay_conn.setSpacing(10)

        gauge_conn = DashGauge()
        gauge_conn.setValue(conn_pct)
        gauge_conn.setStyleSheet(f"""
            QProgressBar {{ border: none; background-color: #1E3448; border-radius: 4px; height: 8px; }}
            QProgressBar::chunk {{ background-color: {conn_color}; border-radius: 4px; }}
        """)

        pct_lbl_conn = QLabel(f"{conn_pct}%")
        pct_lbl_conn.setStyleSheet(f"color: {conn_color}; font-weight: bold; font-size: 11px;")

        h_lay_conn.addWidget(gauge_conn, stretch=1)
        h_lay_conn.addWidget(pct_lbl_conn)

        conn_card.layout().addWidget(h_cont_conn)
        self.row1.addWidget(conn_card)


        #DISPONIBILITÉ
        # Création de la carte originale
        dispo_card = make_card("Disponibilité", "99.8%", "Dernières 24h", "green")

        # Ajout d'un petit badge "Statut OK"
        status_badge = QLabel("● SYSTÈME OPÉRATIONNEL")
        status_badge.setStyleSheet("""
            color: #10B981; 
            font-size: 9px; 
            font-weight: bold; 
            background: rgba(16, 185, 129, 0.1); 
            border-radius: 4px;
            padding: 4px;
            margin-top: 5px;
        """)
        status_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)

        dispo_card.layout().addWidget(status_badge)
        self.row1.addWidget(dispo_card)

        # --- CORRECTION 2 : AFFICHAGE DES GRAPHIQUES ---
        # 1. PHYSICAL READS (Vitesse par seconde)
        current_phys = self.phys_history[-1]


        # On définit le statut : "red" si ça dépasse 50 lectures/sec, sinon "white"
        # Physical Reads Card
        phy_status = "red" if current_phys > 40 else "white"
        phy_card = make_card("Physical Reads", f"{current_phys:.1f} /interval", "Débit disque (Oracle)", phy_status)
        self.spark_phy = Sparkline(color="#EF4444")
        self.spark_phy.set_history(self.phys_history)
        self.spark_phy.update()  # Force le dessin
        phy_card.layout().addWidget(self.spark_phy)
        self.row2.addWidget(phy_card)

        # 2. LOGICAL READS (Vitesse par seconde)
        current_log = self.logi_history[-1]

        log_card = make_card("Logical Reads", f"{current_log:.1f} /interval", "Débit mémoire (Oracle)", "white")
        self.spark_log = Sparkline(color="#0EA5C9")
        self.spark_log.set_history(self.logi_history)
        log_card.layout().addWidget(self.spark_log)
        self.row2.addWidget(log_card)

        #EXECUTION
        # Remplacement de la carte Executions par une carte avec Histogramme
        current_exe = self.exe_history[-1]
        exe_card = make_card("Executions", str(int(current_exe)), "Requêtes / 10s", "white")

        # Ajout de l'histogramme dans la carte
        self.exe_chart = ExecutionBarChart(color="#10B981")  # Un beau vert
        self.exe_chart.set_history(self.exe_history)
        exe_card.layout().addWidget(self.exe_chart)

        self.row2.addWidget(exe_card)

        #COLLISION
        # Définition de la couleur selon le nombre de verrous
        coll_color = "#10B981" if locks == 0 else "#F59E0B" if locks < 5 else "#EF4444"
        coll_status = "green" if locks == 0 else "amber" if locks < 5 else "red"

        coll_card = make_card("Collisions", str(locks), "Conflits d'accès", coll_status)

        # Ajout d'un petit indicateur visuel (Cercle pulsant ou texte d'état)
        status_label = QLabel("● AUCUN CONFLIT" if locks == 0 else "● ATTENTE DÉTECTÉE")
        status_label.setStyleSheet(f"color: {coll_color}; font-size: 10px; font-weight: bold; margin-top: 10px;")
        status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        coll_card.layout().addWidget(status_label)
        self.row2.addWidget(coll_card)


        #DISPERSION
        # On simule un état qualitatif pour la démo
        disp_val = "Faible"  # "Faible" est positif en Oracle (données bien regroupées)
        disp_color = "#10B981"  # Vert

        disp_card = make_card("Dispersion", disp_val, "Répartition charge", "green")

        # On ajoute une petite barre de santé horizontale
        health_bar = QProgressBar()
        health_bar.setRange(0, 100)
        health_bar.setValue(92)  # 92% d'efficacité
        health_bar.setTextVisible(False)
        health_bar.setFixedHeight(4)
        health_bar.setStyleSheet("""
            QProgressBar { background-color: transparent; border-radius: 2px; border: none; }
            QProgressBar::chunk { background-color: #10B981; border-radius: 2px; }
        """)

        disp_card.layout().addStretch()
        disp_card.layout().addWidget(health_bar)
        self.row2.addWidget(disp_card)

        self.table.setRowCount(0)
        if not top_sql:
            self.table.insertRow(0)
            item = QTableWidgetItem("Aucune donnée ORA disponible (ou restrictions de droits actuelles).")
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(0, 0, item)
            self.table.setSpan(0, 0, 1, 5)
        else:
            for row_data in top_sql:
                r = self.table.rowCount()
                self.table.insertRow(r)
                vals = [
                    str(row_data.get("SQL_ID", "")),
                    f"{row_data.get('ELAPSED_TIME', 0) / 1000000:.2f}",
                    f"{row_data.get('CPU_TIME', 0) / 1000000:.2f}",
                    str(row_data.get("EXECUTIONS", 0)),
                    str(row_data.get("SQL_TEXT", "")).replace('\n', ' ').strip()
                ]
                for c, val in enumerate(vals):
                    item = QTableWidgetItem(val)
                    if c < 4: item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.table.setItem(r, c, item)

        self.refresh.setText("↻  Actualiser les métriques")
        self.refresh.setEnabled(True)


# ─────────────────────────────────────────────
#  SECTION 2 — Console SQL
# ─────────────────────────────────────────────
class ConsoleSQLSection(QWidget):
    def __init__(self, db_conn=None):
        super().__init__()
        self.db_conn = db_conn
        self.sql_history = []
        lay = QVBoxLayout(self); lay.setContentsMargins(28, 24, 28, 24); lay.setSpacing(16)
        lay.addWidget(section_header("Console SQL native", "Exécution directe sur Oracle Database"))

        toolbar = QHBoxLayout(); toolbar.setSpacing(10)
        self.btn_exec = QPushButton("▶  Exécuter (F5)"); self.btn_exec.setObjectName("BtnPrimary")
        self.btn_exec.clicked.connect(self._execute); toolbar.addWidget(self.btn_exec)

        btn_format = QPushButton("◈  Formater"); btn_format.setObjectName("BtnGhost")
        btn_format.clicked.connect(self._format_sql); toolbar.addWidget(btn_format)

        btn_clear = QPushButton("⊘  Effacer"); btn_clear.setObjectName("BtnGhost")
        btn_clear.clicked.connect(lambda: self.editor.clear()); toolbar.addWidget(btn_clear)

        toolbar.addStretch()
        lay.addLayout(toolbar)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setStyleSheet("QSplitter::handle { background-color: transparent; }")
        splitter.setHandleWidth(20)

        editor_panel = QWidget()
        ep_lay = QVBoxLayout(editor_panel); ep_lay.setContentsMargins(0, 0, 10, 0); ep_lay.setSpacing(14)

        ed_label = QLabel("ÉDITEUR SQL"); ed_label.setObjectName("CardTitle"); ep_lay.addWidget(ed_label)
        self.editor = QTextEdit(); self.editor.setObjectName("SQLEditor")
        self.editor.setPlaceholderText(
            "-- Saisissez votre requête SQL ici\n"
            "SELECT sql_id, ROUND(elapsed_time/1000000,2) AS elapsed_sec,\n"
            "       ROUND(cpu_time/1000000,2) AS cpu_sec, disk_reads,\n"
            "       executions, SUBSTR(sql_text,1,100) AS sql_preview\n"
            "FROM v$sqlstats\n"
            "WHERE executions > 0\n"
            "ORDER BY elapsed_time DESC\n"
            "FETCH FIRST 20 ROWS ONLY;"
        )
        self.editor.setMinimumHeight(200); ep_lay.addWidget(self.editor, stretch=3)

        res_label = QLabel("RÉSULTATS"); res_label.setObjectName("CardTitle"); ep_lay.addWidget(res_label)
        self.results = QTextEdit(); self.results.setObjectName("SQLResults")
        self.results.setReadOnly(True); self.results.setMinimumHeight(140)
        self.results.setPlaceholderText("Les résultats de vos requêtes s'afficheront ici...")
        ep_lay.addWidget(self.results, stretch=2)
        splitter.addWidget(editor_panel)

        hist_panel = QWidget()
        hp_lay = QVBoxLayout(hist_panel); hp_lay.setContentsMargins(10, 0, 0, 0); hp_lay.setSpacing(10)
        hist_label = QLabel("HISTORIQUE"); hist_label.setObjectName("CardTitle"); hp_lay.addWidget(hist_label)
        self.hist_list = QListWidget(); self.hist_list.setObjectName("HistList")
        self.hist_list.itemClicked.connect(self._load_from_history)
        hp_lay.addWidget(self.hist_list)
        splitter.addWidget(hist_panel)
        splitter.setSizes([720, 200])
        lay.addWidget(splitter, stretch=1)

    def _execute(self):
        sql = self.editor.toPlainText().strip()
        if not sql: return
        self.btn_exec.setEnabled(False)
        self.sql_history.insert(0, sql[:60] + ("..." if len(sql) > 60 else ""))
        self.hist_list.clear()
        for h in self.sql_history[:20]:
            self.hist_list.addItem(f"  {h}")
            
        self.worker = SQLWorker(self.db_conn, sql)
        self.worker.result.connect(self._on_execute_success)
        self.worker.error.connect(self._on_execute_error)
        self.worker.start()

    def _on_execute_success(self, res, elapsed):
        self.btn_exec.setEnabled(True)
        now = datetime.datetime.now().strftime("%H:%M:%S")
        if not res:
            self.results.setPlainText(f"-- Exécuté à {now} --\n\nAucun résultat retourné.")
            return
            
        headers = list(res[0].keys())
        col_widths = {h: len(str(h)) for h in headers}
        for row in res:
            for h in headers:
                val_len = len(str(row[h]))
                if val_len > col_widths[h]:
                    col_widths[h] = val_len
        
        out = f"-- Exécuté à {now} --\n\n"
        out += " | ".join(str(h).ljust(col_widths[h]) for h in headers) + "\n"
        out += "-+-".join("-" * col_widths[h] for h in headers) + "\n"
        for row in res:
            out += " | ".join(str(row[h]).ljust(col_widths[h]) for h in headers) + "\n"
            
        self.results.setPlainText(out)

    def _on_execute_error(self, err):
        self.btn_exec.setEnabled(True)
        now = datetime.datetime.now().strftime("%H:%M:%S")
        self.results.setPlainText(f"-- Erreur d'exécution à {now} --\n\n{err}")

    def _format_sql(self):
        sql = self.editor.toPlainText().upper()
        for kw in ["SELECT", "FROM", "WHERE", "JOIN", "LEFT", "RIGHT", "INNER", "ORDER BY", "GROUP BY", "HAVING", "FETCH"]:
            sql = sql.replace(kw, f"\n{kw}")
        self.editor.setPlainText(sql.strip())

    def _load_from_history(self, item):
        idx = self.hist_list.row(item)
        if idx < len(self.sql_history):
            self.editor.setPlainText(self.sql_history[idx])


# ─────────────────────────────────────────────
#  SECTION 3 — Quick Wins
# ─────────────────────────────────────────────
class QuickWinsSection(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self); lay.setContentsMargins(28, 24, 28, 24); lay.setSpacing(20)
        lay.addWidget(section_header("Recommandations Quick Wins", "Optimisations proposées par l'IA basées sur les statistiques Oracle"))

        top_row = QHBoxLayout()
        self.analyze_btn = QPushButton("⚡  Analyser les performances et générer des recommandations")
        self.analyze_btn.setObjectName("BtnAmber"); self.analyze_btn.clicked.connect(self._analyze)
        top_row.addWidget(self.analyze_btn); top_row.addStretch()
        lay.addLayout(top_row)

        self.qw_container = QVBoxLayout(); self.qw_container.setSpacing(12)
        lay.addLayout(self.qw_container)

        self.recommendations = [
            {"type": "INDEX", "priority": "HAUTE", "priority_color": "#EF4444",
             "title": "Ajouter un index sur movies.title",
             "desc": "La colonne title est utilisée dans 82% des requêtes SELECT avec clause WHERE. L'absence d'index cause 12 400 Physical Reads par exécution.",
             "sql": "CREATE INDEX idx_movies_title ON movies(title);",
             "gain": "↓ 75% Physical Reads estimé", "applied": False},
            {"type": "REQUÊTE", "priority": "MOYENNE", "priority_color": "#F59E0B",
             "title": "Réécrire la jointure sur ratings",
             "desc": "La requête SQL_ID 7x9k2mp3 effectue un produit cartésien partiel. Ajouter une condition de jointure explicite réduirait le CPU Time de 40%.",
             "sql": "-- Remplacer :\nSELECT * FROM movies m, ratings r WHERE m.id = r.movie_id\n-- Par :\nSELECT * FROM movies m\nINNER JOIN ratings r ON m.id = r.movie_id",
             "gain": "↓ 40% CPU Time estimé", "applied": False},
            {"type": "PARTITION", "priority": "BASSE", "priority_color": "#0EA5C9",
             "title": "Partitionner la table ratings par année",
             "desc": "La table ratings contient 26M lignes. Un partitionnement par année de sortie permettrait d'éliminer les partitions non pertinentes.",
             "sql": "-- Nécessite une migration de table.\n-- Voir la documentation Oracle Partitioning.",
             "gain": "↓ 60% Logical Reads sur requêtes par date", "applied": False},
        ]
        self._render_recommendations()
        lay.addStretch()

    def _render_recommendations(self):
        while self.qw_container.count():
            item = self.qw_container.takeAt(0)
            if item.widget(): item.widget().deleteLater()

        for i, rec in enumerate(self.recommendations):
            card = QFrame()
            card.setObjectName("QWCardApplied" if rec["applied"] else "QWCard")
            card_lay = QVBoxLayout(card); card_lay.setContentsMargins(18, 16, 18, 16); card_lay.setSpacing(10)

            header = QHBoxLayout()
            type_badge = QLabel(f"  {rec['type']}  ")
            type_badge.setStyleSheet("background-color: #1E3448; color: #0EA5C9; font-size: 11px; font-weight: bold; border-radius: 6px; padding: 2px 6px;")
            header.addWidget(type_badge)
            prio = QLabel(f"  Priorité {rec['priority']}  ")
            prio.setStyleSheet(f"background-color: {rec['priority_color']}22; color: {rec['priority_color']}; font-size: 11px; font-weight: bold; border-radius: 6px; padding: 2px 6px;")
            header.addWidget(prio); header.addStretch()
            if rec["applied"]:
                applied_lbl = QLabel("✓  Appliqué")
                applied_lbl.setStyleSheet("color: #10B981; font-size: 12px; font-weight: bold;")
                header.addWidget(applied_lbl)
            card_lay.addLayout(header)

            title = QLabel(rec["title"])
            title.setStyleSheet("color: #FFFFFF; font-size: 14px; font-weight: bold;")
            card_lay.addWidget(title)

            desc = QLabel(rec["desc"])
            desc.setStyleSheet("color: #94A3B8; font-size: 12px;"); desc.setWordWrap(True)
            card_lay.addWidget(desc)

            sql_block = QFrame()
            sql_block.setStyleSheet("background-color: #060E1A; border: 1px solid #0891B2; border-radius: 6px;")
            sql_lay = QVBoxLayout(sql_block); sql_lay.setContentsMargins(10, 8, 10, 8)
            sql_lbl = QLabel(rec["sql"])
            sql_lbl.setStyleSheet("color: #22D3EE; font-size: 11px; font-family: 'Consolas', monospace;")
            sql_lbl.setWordWrap(True); sql_lay.addWidget(sql_lbl)
            card_lay.addWidget(sql_block)

            footer = QHBoxLayout()
            gain = QLabel(f"⚡  {rec['gain']}")
            gain.setStyleSheet("color: #10B981; font-size: 12px;"); footer.addWidget(gain); footer.addStretch()
            if not rec["applied"]:
                apply_btn = QPushButton("✓  Appliquer après confirmation"); apply_btn.setObjectName("BtnSuccess")
                apply_btn.clicked.connect(lambda _, idx=i: self._confirm_apply(idx))
                footer.addWidget(apply_btn)
            card_lay.addLayout(footer)
            self.qw_container.addWidget(card)

    def _analyze(self):
        self.analyze_btn.setEnabled(False); self.analyze_btn.setText("⏳  Analyse en cours...")
        QTimer.singleShot(1500, self._finish_analyze)

    def _finish_analyze(self):
        self.analyze_btn.setEnabled(True)
        self.analyze_btn.setText("⚡  Analyser les performances et générer des recommandations")
        QMessageBox.information(self, "Analyse terminée", "3 recommandations Quick Wins générées.\n(Connecter ici l'appel Ollama avec les stats V$SQLSTATS)")

    def _confirm_apply(self, idx):
        rec = self.recommendations[idx]
        reply = QMessageBox.question(self, "Confirmer l'application",
            f"Voulez-vous appliquer la recommandation :\n\n« {rec['title']} »\n\nSQL :\n{rec['sql']}\n\nCette modification sera appliquée à la base Oracle.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.recommendations[idx]["applied"] = True
            self._render_recommendations()
            QMessageBox.information(self, "Succès", f"Recommandation appliquée avec succès !\n\n{rec['gain']}")


# ─────────────────────────────────────────────
#  SECTION 4 — Gestionnaire IA
# ─────────────────────────────────────────────
class IAManagerSection(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self); lay.setContentsMargins(28, 24, 28, 24); lay.setSpacing(20)
        lay.addWidget(section_header("Gestionnaire de modèle IA", "Pilotage Ollama — choix du modèle, monitoring des ressources"))

        # Statut actuel
        status_card = QFrame(); status_card.setObjectName("Card")
        sc_lay = QHBoxLayout(status_card); sc_lay.setContentsMargins(20, 16, 20, 16); sc_lay.setSpacing(24)
        for val, key, color in [
            ("● Actif", "Statut Ollama", "#10B981"), ("llama3.2:3b", "Modèle actif", "#FFFFFF"),
            ("2.1 Go / 16 Go", "RAM utilisée", "#F59E0B"), ("12%", "CPU utilisé", "#FFFFFF"),
            ("380ms", "Temps de réponse moy.", "#0EA5C9"),
        ]:
            col_w = QVBoxLayout(); col_w.setSpacing(2)
            v = QLabel(val); v.setStyleSheet(f"color: {color}; font-size: 16px; font-weight: bold;")
            k = QLabel(key); k.setObjectName("CardSub")
            col_w.addWidget(v); col_w.addWidget(k); sc_lay.addLayout(col_w)
        lay.addWidget(status_card)

        # Changer de modèle
        lay.addWidget(section_header("Changer de modèle"))
        change_card = QFrame(); change_card.setObjectName("Card")
        cc_lay = QVBoxLayout(change_card); cc_lay.setContentsMargins(20, 16, 20, 16); cc_lay.setSpacing(14)

        model_row = QHBoxLayout(); model_row.setSpacing(12)
        model_lbl = QLabel("Modèle disponible :"); model_lbl.setStyleSheet("color: #94A3B8; font-size: 13px;")
        model_row.addWidget(model_lbl)

        self.model_combo = QComboBox(); self.model_combo.setObjectName("Field"); self.model_combo.setFixedWidth(280)
        for m in ["llama3.2:3b (actif)", "llama3.2:1b (léger)", "mistral:7b-q4", "codellama:7b", "phi3:mini"]:
            self.model_combo.addItem(m)
        model_row.addWidget(self.model_combo); model_row.addStretch()

        change_btn = QPushButton("⇄  Changer de modèle"); change_btn.setObjectName("BtnAmber")
        change_btn.clicked.connect(self._change_model); model_row.addWidget(change_btn)
        cc_lay.addLayout(model_row)

        info = QLabel("⚠  Le changement de modèle s'effectue sans redémarrage de l'application. "
                      "Les modèles non présents localement seront téléchargés automatiquement.")
        info.setStyleSheet("color: #4A7A9B; font-size: 11px;"); info.setWordWrap(True)
        cc_lay.addWidget(info); lay.addWidget(change_card)

        # Modèles installés
        lay.addWidget(section_header("Modèles installés localement"))
        models_table = QTableWidget(3, 4)
        models_table.setHorizontalHeaderLabels(["Modèle", "Taille", "RAM requise", "Statut"])
        models_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        models_table.verticalHeader().setVisible(False)
        models_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        models_table.setFixedHeight(120)
        for r, row in enumerate([
            ("llama3.2:3b", "2.0 Go", "4 Go min", "● Actif"),
            ("mistral:7b-q4", "4.1 Go", "8 Go min", "Disponible"),
            ("phi3:mini", "2.3 Go", "4 Go min", "Disponible"),
        ]):
            for c, val in enumerate(row):
                item = QTableWidgetItem(val); item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if c == 3 and "Actif" in val: item.setForeground(QColor("#10B981"))
                models_table.setItem(r, c, item)
        lay.addWidget(models_table); lay.addStretch()

    def _change_model(self):
        model = self.model_combo.currentText().split(" ")[0]
        reply = QMessageBox.question(self, "Changer de modèle",
            f"Passer au modèle : {model} ?\n\nL'application continuera à fonctionner pendant le chargement.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            QMessageBox.information(self, "Changement de modèle", f"Modèle {model} chargé avec succès.\n(Connecter ici l'API Ollama /api/pull)")


# ─────────────────────────────────────────────
#  SECTION 5 — Gestion des utilisateurs
# ─────────────────────────────────────────────
class UsersSection(QWidget):
    def __init__(self, db_conn=None):
        super().__init__()
        self.db_conn = db_conn
        self.users = []
        
        # Récupération en temps réel des utilisateurs Oracle ayant les rôles de l'application
        if self.db_conn:
            try:
                from datax.db.DatabaseModuleController import DatabaseModuleController
                db_ctrl = DatabaseModuleController(self.db_conn)
                # Le contrôleur gère la DB et délègue au modèle UserSession
                self.users = db_ctrl.get_all_users()
            except Exception:
                pass
                
        # Fallback simulation si aucune table système accessible
        if not self.users:
            self.users = [
                {"login": "sophie.martin", "role": "Utilisateur", "tables": "EMPLOYEES, DEPARTMENTS", "status": "Actif"},
                {"login": "pierre.dupont", "role": "Management", "tables": "Toutes (lecture)", "status": "Actif"},
                {"login": "admin", "role": "Administrateur", "tables": "Toutes", "status": "Actif"},
                {"login": "lucie.bernard", "role": "Utilisateur", "tables": "PROJECTS", "status": "Inactif"},
            ]
        lay = QVBoxLayout(self); lay.setContentsMargins(28, 24, 28, 24); lay.setSpacing(20)
        lay.addWidget(section_header("Gestion des utilisateurs", "Création, modification et suppression des comptes Oracle"))

        tb = QHBoxLayout(); tb.setSpacing(10)
        add_btn = QPushButton("＋  Nouvel utilisateur"); add_btn.setObjectName("BtnPrimary")
        add_btn.clicked.connect(self._add_user); tb.addWidget(add_btn); tb.addStretch()

        search_lbl = QLabel("Rechercher :"); search_lbl.setStyleSheet("color: #94A3B8; font-size: 13px;")
        tb.addWidget(search_lbl)
        self.search = QLineEdit(); self.search.setObjectName("Field")
        self.search.setPlaceholderText("Identifiant ou rôle..."); self.search.setFixedWidth(220)
        tb.addWidget(self.search); lay.addLayout(tb)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Identifiant", "Rôle", "Tables accessibles", "Statut", "Actions"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        lay.addWidget(self.table); self._refresh_table(); lay.addStretch()

    def _refresh_table(self):
        self.table.setRowCount(0)
        for user in self.users:
            r = self.table.rowCount(); self.table.insertRow(r)
            for c, val in enumerate([user["login"], user["role"], user["tables"], user["status"]]):
                item = QTableWidgetItem(val); item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if val == "Actif": item.setForeground(QColor("#10B981"))
                elif val == "Inactif": item.setForeground(QColor("#EF4444"))
                elif user["role"] == "Administrateur": item.setForeground(QColor("#7C3AED"))
                elif user["role"] == "Management": item.setForeground(QColor("#F59E0B"))
                self.table.setItem(r, c, item)

            btn_w = QWidget()
            btn_lay = QHBoxLayout(btn_w); btn_lay.setContentsMargins(4, 2, 4, 2); btn_lay.setSpacing(6)
            edit_btn = QPushButton("Modifier")
            edit_btn.setStyleSheet("background:#1E3448;color:#0EA5C9;border:none;border-radius:6px;padding:4px 10px;font-size:11px;")
            edit_btn.clicked.connect(lambda _, u=user: self._edit_user(u))
            del_btn = QPushButton("Supprimer")
            del_btn.setStyleSheet("background:#2D1515;color:#EF4444;border:none;border-radius:6px;padding:4px 10px;font-size:11px;")
            del_btn.clicked.connect(lambda _, u=user: self._delete_user(u))
            btn_lay.addWidget(edit_btn); btn_lay.addWidget(del_btn)
            self.table.setCellWidget(r, 4, btn_w)
            self.table.setRowHeight(r, 42)

    def _add_user(self):
        dlg = UserDialog(self)
        if dlg.exec():
            data = dlg.get_data()
            if self.db_conn:
                from datax.db.DatabaseModuleController import DatabaseModuleController
                db_ctrl = DatabaseModuleController(self.db_conn)
                
                # Tentative de création formelle Oracle
                success, msg = db_ctrl.create_user(data["login"], data["password"], data["role"])
                if success:
                    QMessageBox.information(self, "Succès", msg)
                    # Rafraîchissement live depuis la BDD !
                    self.users = db_ctrl.get_all_users()
                    self._refresh_table()
                else:
                    QMessageBox.warning(self, "Erreur de création", msg)
            else:
                self.users.append(data)
                self._refresh_table()

    def _edit_user(self, user):
        dlg = UserDialog(self, user)
        if dlg.exec():
            user.update(dlg.get_data()); self._refresh_table()

    def _delete_user(self, user):
        if user["login"] == "admin" or user["login"] == "admin_datax":
            QMessageBox.warning(self, "Impossible", "Impossible de supprimer le compte administrateur principal.")
            return
        reply = QMessageBox.question(self, "Confirmer la suppression",
            f"Supprimer définitivement l'utilisateur Oracle « {user['login']} » ?\n\nCette action est irréversible et détruira la session de l'utilisateur.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            
        if reply == QMessageBox.StandardButton.Yes:
            if self.db_conn:
                from datax.db.DatabaseModuleController import DatabaseModuleController
                db_ctrl = DatabaseModuleController(self.db_conn)
                success, msg = db_ctrl.delete_user(user["login"])
                
                if success:
                    QMessageBox.information(self, "Supprimé", msg)
                    self.users = db_ctrl.get_all_users()
                    self._refresh_table()
                else:
                    QMessageBox.warning(self, "Erreur", msg)
            else:
                self.users.remove(user)
                self._refresh_table()
                QMessageBox.information(self, "Supprimé", f"L'utilisateur {user['login']} a été supprimé.")


class UserDialog(QDialog):
    def __init__(self, parent, user=None):
        super().__init__(parent)
        self.setWindowTitle("Utilisateur" if not user else f"Modifier — {user['login']}")
        self.setMinimumWidth(420); self.setStyleSheet(BASE_QSS)
        lay = QVBoxLayout(self); lay.setContentsMargins(24, 24, 24, 24); lay.setSpacing(14)

        form = QFormLayout(); form.setSpacing(10)
        self.login_f = QLineEdit(); self.login_f.setObjectName("Field")
        self.pass_f = QLineEdit(); self.pass_f.setObjectName("Field"); self.pass_f.setEchoMode(QLineEdit.EchoMode.Password)
        self.role_f = QComboBox(); self.role_f.setObjectName("Field")
        self.role_f.addItems(["Utilisateur", "Management", "Administrateur"])

        for lbl, widget in [("Identifiant *", self.login_f), ("Mot de passe *", self.pass_f),
                             ("Rôle *", self.role_f)]:
            lbl_w = QLabel(lbl); lbl_w.setStyleSheet("color: #94A3B8; font-size: 12px;")
            form.addRow(lbl_w, widget)

        if user:
            self.login_f.setText(user["login"]); self.role_f.setCurrentText(user["role"])
            self.login_f.setEnabled(False) # On interdit le renommage pour des raisons de DB
        lay.addLayout(form)

        btns = QHBoxLayout(); btns.setSpacing(10); btns.addStretch()
        cancel = QPushButton("Annuler"); cancel.setObjectName("BtnGhost"); cancel.clicked.connect(self.reject)
        save = QPushButton("Enregistrer"); save.setObjectName("BtnPrimary"); save.clicked.connect(self._validate)
        btns.addWidget(cancel); btns.addWidget(save); lay.addLayout(btns)

    def _validate(self):
        if not self.login_f.text():
            QMessageBox.warning(self, "Champ requis", "L'identifiant est obligatoire."); return
        if not self.pass_f.text() and self.login_f.isEnabled():
            QMessageBox.warning(self, "Champ requis", "Le mot de passe est obligatoire pour la création."); return
        self.accept()

    def get_data(self):
        return {
            "login": self.login_f.text(), 
            "password": self.pass_f.text(),
            "role": self.role_f.currentText()
        }




# ─────────────────────────────────────────────
#  FENÊTRE PRINCIPALE — Vue Administrateur
# ─────────────────────────────────────────────
class AdminView(QMainWindow):
    def __init__(self, username="Administrateur", db_conn=None, on_logout=None):
        super().__init__()
        self.username = username
        self.db_conn = db_conn
        self.on_logout = on_logout

        self.setWindowTitle("DataX — Vue Administrateur")
        self.setMinimumSize(1200, 750)
        self.resize(1400, 850)
        self.setStyleSheet(BASE_QSS)
        self._build_ui()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)

        # Topbar
        topbar = Topbar(
            subtitle="Console Administrateur — Oracle Database",
            username=self.username,
            accent_color="#7C3AED",
            badge_color="#7C3AED",
            indicators=[
                ("● Oracle connecté", "#10B981"),
                ("● Ollama actif", "#F59E0B"),
                ("● 18 connexions actives", "#0EA5C9"),
            ]
        )
        root.addWidget(topbar)

        # Corps (navbar + contenu)
        body = QHBoxLayout(); body.setContentsMargins(0, 0, 0, 0); body.setSpacing(0)

        # Navbar
        nav_items = [
            ("📊  Dashboard", 0),
            ("⌨️  Console SQL", 1),
            ("⚡  Quick Wins IA", 2),
            ("🤖  Gestionnaire IA", 3),
            ("👥  Utilisateurs", 4),
            ("💬  Chat NL→SQL", 5),
        ]
        self.navbar = Navbar(nav_items, accent_color="#0891B2")
        self.navbar.section_changed.connect(self._switch)
        self.navbar.logout_requested.connect(self._do_logout)
        body.addWidget(self.navbar)

        # StatusBar (créé avant les sections car ChatSection en a besoin)
        self.status_bar = AppStatusBar("Dashboard chargé · Oracle connecté")

        # Sections empilées
        self.stack = QStackedWidget()

        # Tables accessibles par admin (toutes)
        admin_tables = list(self.db_conn.schema.keys()) if self.db_conn else ["TITLE_BASICS", "TITLE_RATINGS", "NAME_BASICS", "TITLE_PRINCIPALS", "TITLE_EPISODE", "TITLE_AKAS", "TITLE_DIRECTORS", "TITLE_WRITERS", "NAME_TITLES"]

        # Sections 0-4 (dashboard classiques) — chacune dans son propre scroll
        for sec in [DashboardSection(db_conn=self.db_conn), ConsoleSQLSection(db_conn=self.db_conn), QuickWinsSection(),
                     IAManagerSection(), UsersSection(db_conn=self.db_conn)]:
            scroll = QScrollArea(); scroll.setWidgetResizable(True)
            scroll.setWidget(sec)
            self.stack.addWidget(scroll)

        # Section 5 : Chat IA (composant partagé — gère son propre scroll)
        chat = ChatSection(
            username=self.username,
            accessible_tables=admin_tables,
            status_bar=self.status_bar,
            db_conn=self.db_conn,
        )
        self.stack.addWidget(chat)

        body.addWidget(self.stack)

        root.addLayout(body, stretch=1)

        # StatusBar (ajouté au layout)
        root.addWidget(self.status_bar)

    def _switch(self, idx):
        self.stack.setCurrentIndex(idx)
        labels = ["Dashboard", "Console SQL", "Quick Wins", "Gestionnaire IA", "Utilisateurs", "Chat NL→SQL"]
        self.status_bar.set_text(f"Section active : {labels[idx]}")

    def _do_logout(self):
        reply = QMessageBox.question(self, "Déconnexion", "Voulez-vous vous déconnecter ?",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        if reply == QMessageBox.StandardButton.Yes:
            self.close()
            if self.on_logout: self.on_logout()


# ─────────────────────────────────────────────
#  Point d'entrée
# ─────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = AdminView(username="Administrateur")
    window.show()
    sys.exit(app.exec())