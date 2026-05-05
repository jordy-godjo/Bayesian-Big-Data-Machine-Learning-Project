"""
DataX — Vue Utilisateur
PyQt6 — Utilise les composants partagés + Navbar
Sections : Chat IA, Tableau de bord, Mes tables, Historique
"""

import sys
import datetime
from PyQt6.QtWidgets import (
    QApplication, QMessageBox, QWidget, QMainWindow, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QFrame, QScrollArea,
    QSizePolicy, QListWidget, QListWidgetItem, QStackedWidget
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal

from components.styles import BASE_QSS
from components.topbar import Topbar
from components.statusbar import AppStatusBar
from components.navbar import Navbar
from components.cards import make_card, make_kpi_card, make_section_title, section_header
from components.chat import ChatSection


# ─────────────────────────────────────────────
#  Worker — chargement des stats de tables
# ─────────────────────────────────────────────
class TableStatsWorker(QThread):
    """Requête Oracle asynchrone pour récupérer les stats de tables."""
    result = pyqtSignal(dict)

    def __init__(self, db_conn, table_names):
        super().__init__()
        self.db_conn = db_conn
        self.table_names = table_names

    def run(self):
        stats = {}
        try:
            names_list = ", ".join(f"'{t}'" for t in self.table_names)
            rows = self.db_conn.execute(
                f"SELECT table_name, NVL(num_rows, 0) AS num_rows "
                f"FROM all_tables "
                f"WHERE owner = 'ADMIN_DATAX' AND table_name IN ({names_list})"
            )
            for row in rows:
                tn = row.get("TABLE_NAME", "")
                stats[tn] = {"num_rows": int(row.get("NUM_ROWS", 0))}

            cmts = self.db_conn.execute(
                f"SELECT table_name, NVL(comments, '') AS comments "
                f"FROM all_tab_comments "
                f"WHERE owner = 'ADMIN_DATAX' AND table_name IN ({names_list})"
            )
            for row in cmts:
                tn = row.get("TABLE_NAME", "")
                stats.setdefault(tn, {})["comment"] = row.get("COMMENTS", "")
        except Exception:
            pass
        self.result.emit(stats)


# ─────────────────────────────────────────────
#  SECTION 2 — Tableau de bord
# ─────────────────────────────────────────────
class UserDashboardSection(QWidget):
    def __init__(self, accessible_tables, db_conn=None):
        super().__init__()
        self.db_conn = db_conn
        lay = QVBoxLayout(self); lay.setContentsMargins(28, 24, 28, 24); lay.setSpacing(20)
        lay.addWidget(section_header("Tableau de bord", "État du système et métriques en temps réel"))

        # Cartes de statut
        lay.addWidget(make_section_title("ÉTAT DU SYSTÈME"))
        row1 = QHBoxLayout(); row1.setSpacing(12)

        conn_label = "● Connecté" if db_conn else "● Déconnecté"
        conn_color = "#10B981" if db_conn else "#EF4444"
        conn_sub   = f"Rôle : {db_conn.get_role()}" if db_conn else "Oracle Database"
        row1.addWidget(make_kpi_card(conn_label, "Base de données", conn_color, sub=conn_sub))

        table_count = str(len(accessible_tables))
        row1.addWidget(make_kpi_card(table_count, "Tables accessibles", "#0EA5C9", sub="Schéma admin_dataX"))
        lay.addLayout(row1)

        # Tables accessibles
        lay.addWidget(make_section_title("TABLES ACCESSIBLES"))

        tables_card = QFrame(); tables_card.setObjectName("Card")
        tc_lay = QVBoxLayout(tables_card); tc_lay.setContentsMargins(20, 16, 20, 16); tc_lay.setSpacing(10)

        for t in accessible_tables:
            t_row = QHBoxLayout(); t_row.setSpacing(10)
            dot = QLabel("▸"); dot.setStyleSheet("color: #0891B2; font-size: 14px;"); dot.setFixedWidth(16)
            t_row.addWidget(dot)
            name = QLabel(t); name.setStyleSheet("color: #FFFFFF; font-size: 14px; font-weight: bold;")
            t_row.addWidget(name)
            t_row.addStretch()
            privs = db_conn._privileges.get(t, set()) if db_conn else set()
            if privs:
                badge_text  = " / ".join(sorted(privs))
                badge_color = "#8B5CF6" if "INSERT" in privs or "UPDATE" in privs else "#0891B2"
            else:
                badge_text  = "Lecture seule"
                badge_color = "#0891B2"
            access_lbl = QLabel(badge_text)
            access_lbl.setStyleSheet(f"color: #FFFFFF; font-size: 11px; background-color: {badge_color}; "
                                     "border-radius: 6px; padding: 2px 8px;")
            t_row.addWidget(access_lbl)
            tc_lay.addLayout(t_row)

        tc_lay.addSpacing(8)
        info = QLabel(f"Vous avez accès à {len(accessible_tables)} table(s). "
                     f"Vos requêtes sont automatiquement filtrées selon vos droits.")
        info.setStyleSheet("color: #4A7A9B; font-size: 11px;"); info.setWordWrap(True)
        tc_lay.addWidget(info)
        lay.addWidget(tables_card)

        lay.addStretch()


# ─────────────────────────────────────────────
#  SECTION 3 — Mes tables (détails)
# ─────────────────────────────────────────────
class UserTablesSection(QWidget):
    def __init__(self, accessible_tables, db_conn=None):
        super().__init__()
        self.db_conn = db_conn
        self._row_labels  = {}   # table_name → QLabel pour le nb de lignes
        self._desc_labels = {}   # table_name → QLabel pour la description

        lay = QVBoxLayout(self); lay.setContentsMargins(28, 24, 28, 24); lay.setSpacing(20)
        lay.addWidget(section_header("Mes tables", "Détails des tables Oracle auxquelles vous avez accès"))

        for t in accessible_tables:
            # Colonnes connues depuis le schéma chargé à la connexion
            cols_count = len(db_conn.schema.get(t, {}).get("columns", [])) if db_conn else "—"

            # Privilèges réels sur la table
            privs = db_conn._privileges.get(t, set()) if db_conn else set()
            if privs:
                badge_text  = "  " + " / ".join(sorted(privs)) + "  "
                badge_color = "#8B5CF6" if "INSERT" in privs or "UPDATE" in privs else "#0891B2"
            else:
                badge_text  = "  Lecture seule  "
                badge_color = "#0891B2"

            card = QFrame(); card.setObjectName("Card")
            c_lay = QVBoxLayout(card); c_lay.setContentsMargins(20, 16, 20, 16); c_lay.setSpacing(10)

            # En-tête
            header = QHBoxLayout()
            icon = QLabel("📋"); icon.setStyleSheet("font-size: 20px;"); header.addWidget(icon)
            name_lbl = QLabel(t); name_lbl.setStyleSheet("color: #FFFFFF; font-size: 16px; font-weight: bold;")
            header.addWidget(name_lbl); header.addStretch()

            badge = QLabel(badge_text)
            badge.setStyleSheet(f"background-color: {badge_color}; color: #FFFFFF; font-size: 10px; "
                                "font-weight: bold; border-radius: 8px; padding: 2px 8px;")
            header.addWidget(badge)
            c_lay.addLayout(header)

            # Description (commentaire Oracle, chargé de façon asynchrone)
            desc_lbl = QLabel("Chargement…")
            desc_lbl.setStyleSheet("color: #94A3B8; font-size: 12px;"); desc_lbl.setWordWrap(True)
            c_lay.addWidget(desc_lbl)
            self._desc_labels[t] = desc_lbl

            # Métriques
            metrics = QHBoxLayout(); metrics.setSpacing(20)

            # Lignes (chargées asynchronement)
            m_rows = QVBoxLayout(); m_rows.setSpacing(2)
            rows_val = QLabel("…"); rows_val.setStyleSheet("color: #0EA5C9; font-size: 18px; font-weight: bold;")
            rows_key = QLabel("Lignes"); rows_key.setStyleSheet("color: #4A7A9B; font-size: 10px;")
            m_rows.addWidget(rows_val); m_rows.addWidget(rows_key)
            metrics.addLayout(m_rows)
            self._row_labels[t] = rows_val

            # Colonnes (connues immédiatement)
            m_cols = QVBoxLayout(); m_cols.setSpacing(2)
            cols_val = QLabel(str(cols_count)); cols_val.setStyleSheet("color: #0EA5C9; font-size: 18px; font-weight: bold;")
            cols_key = QLabel("Colonnes"); cols_key.setStyleSheet("color: #4A7A9B; font-size: 10px;")
            m_cols.addWidget(cols_val); m_cols.addWidget(cols_key)
            metrics.addLayout(m_cols)

            metrics.addStretch()

            example = QLabel(f"SELECT * FROM ADMIN_DATAX.{t} FETCH FIRST 10 ROWS ONLY")
            example.setStyleSheet("color: #22D3EE; font-size: 11px; font-family: 'Consolas', monospace; "
                                  "background-color: #060E1A; border-radius: 6px; padding: 6px 10px;")
            metrics.addWidget(example)
            c_lay.addLayout(metrics)

            lay.addWidget(card)

        lay.addStretch()

        # Chargement asynchrone des stats (lignes + commentaires)
        if db_conn and accessible_tables:
            self._worker = TableStatsWorker(db_conn, accessible_tables)
            self._worker.result.connect(self._apply_stats)
            self._worker.start()

    def _apply_stats(self, stats: dict):
        for t, lbl in self._row_labels.items():
            num = stats.get(t, {}).get("num_rows", None)
            lbl.setText(f"{num:,}".replace(",", " ") if isinstance(num, int) else "N/A")
        for t, lbl in self._desc_labels.items():
            comment = stats.get(t, {}).get("comment", "")
            lbl.setText(comment if comment else "Table Oracle — aucun commentaire défini.")


# ─────────────────────────────────────────────
#  SECTION 4 — Historique
# ─────────────────────────────────────────────
class UserHistorySection(QWidget):
    _MSG_EMPTY  = "Aucune requête pour l'instant.\nPosez votre première question dans le Chat IA !"
    _MSG_NO_HIT = "Aucun résultat pour cette recherche."

    def __init__(self):
        super().__init__()
        self.history = []

        lay = QVBoxLayout(self); lay.setContentsMargins(28, 24, 28, 24); lay.setSpacing(16)
        lay.addWidget(section_header("Historique des requêtes", "Retrouvez toutes vos questions posées à l'assistant IA"))

        # Toolbar
        tb = QHBoxLayout(); tb.setSpacing(10)
        self.count_lbl = QLabel("0 requête(s)")
        self.count_lbl.setStyleSheet("color: #94A3B8; font-size: 12px;")
        tb.addWidget(self.count_lbl); tb.addStretch()

        clear_btn = QPushButton("🗑  Effacer l'historique"); clear_btn.setObjectName("BtnGhost")
        clear_btn.clicked.connect(self._clear_history)
        tb.addWidget(clear_btn)
        lay.addLayout(tb)

        # Barre de recherche
        self.search_input = QLineEdit()
        self.search_input.setObjectName("InputField")
        self.search_input.setPlaceholderText("🔍  Rechercher dans l'historique...")
        self.search_input.setFixedHeight(36)
        self.search_input.textChanged.connect(self._filter_history)
        lay.addWidget(self.search_input)

        # Liste
        self.history_list = QListWidget(); self.history_list.setObjectName("HistList")
        self.history_list.setStyleSheet(
            "QListWidget { background-color: #0D2137; border: 1px solid #1E3448; "
            "border-radius: 8px; color: #F0F9FF; font-size: 13px; outline: none; }"
            "QListWidget::item { padding: 10px 14px; border-bottom: 1px solid #1E3448; }"
            "QListWidget::item:hover { background-color: #132030; }"
        )
        lay.addWidget(self.history_list)

        # Message vide
        self.empty_label = QLabel(self._MSG_EMPTY)
        self.empty_label.setStyleSheet("color: #3D566E; font-size: 13px;")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.empty_label)

        lay.addStretch()

    def add_entry(self, text: str):
        """Ajoute une entrée à l'historique (appelé par ChatSection)."""
        now = datetime.datetime.now().strftime("%H:%M")
        self.history.append(text)
        item = QListWidgetItem(f"  {now}  ·  {text}")
        self.history_list.insertItem(0, item)
        self.count_lbl.setText(f"{len(self.history)} requête(s)")
        # Ré-appliquer le filtre pour que le nouvel élément soit visible ou non
        self._filter_history(self.search_input.text())

    def _filter_history(self, text: str):
        """Filtre la liste selon le texte saisi."""
        query = text.strip().lower()
        visible = 0
        for i in range(self.history_list.count()):
            item = self.history_list.item(i)
            match = not query or query in item.text().lower()
            item.setHidden(not match)
            if match:
                visible += 1

        if self.history_list.count() == 0:
            self.empty_label.setText(self._MSG_EMPTY)
            self.empty_label.setVisible(True)
        elif query and visible == 0:
            self.empty_label.setText(self._MSG_NO_HIT)
            self.empty_label.setVisible(True)
        else:
            self.empty_label.setVisible(False)

    def _clear_history(self):
        reply = QMessageBox.question(None, "Effacer l'historique",
                                    "Supprimer tout l'historique des requêtes ?",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.history.clear()
            self.history_list.clear()
            self.count_lbl.setText("0 requête(s)")
            self.search_input.clear()
            self.empty_label.setText(self._MSG_EMPTY)
            self.empty_label.setVisible(True)


# ─────────────────────────────────────────────
#  FENÊTRE PRINCIPALE — Vue Utilisateur
# ─────────────────────────────────────────────
class UserView(QMainWindow):

    def __init__(self, username: str = "Utilisateur", accessible_tables: list = None, db_conn=None, on_logout=None):
        super().__init__()
        self.username = username
        self.accessible_tables = accessible_tables or ["EMPLOYEES", "DEPARTMENTS", "PROJECTS"]
        self.db_conn = db_conn
        self.on_logout = on_logout

        self.setWindowTitle("DataX — Vue Utilisateur")
        self.setMinimumSize(1100, 700)
        self.resize(1280, 780)
        self.setStyleSheet(BASE_QSS)
        self._build_ui()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)

        # Topbar
        topbar = Topbar(
            subtitle="Oracle Database — Assistant IA",
            username=self.username,
            accent_color="#0891B2",
            badge_color="#0891B2",
            indicators=[
                ("● Connecté" if self.db_conn else "● Déconnecté",
                 "#10B981" if self.db_conn else "#EF4444"),
                (f"Tables : {len(self.accessible_tables)}", "#94A3B8"),
            ]
        )
        root.addWidget(topbar)

        # Corps (navbar + contenu)
        body = QHBoxLayout(); body.setContentsMargins(0, 0, 0, 0); body.setSpacing(0)

        # Navbar
        nav_items = [
            ("💬  Chat IA", 0),
            ("📊  Tableau de bord", 1),
            ("📋  Mes tables", 2),
            ("📜  Historique", 3),
        ]
        self.navbar = Navbar(nav_items, accent_color="#0891B2")
        self.navbar.section_changed.connect(self._switch)
        self.navbar.logout_requested.connect(self._do_logout)
        body.addWidget(self.navbar)

        # StatusBar (créé avant les sections car ChatSection en a besoin)
        self.status_bar = AppStatusBar("Prêt · Posez votre première question")

        # Sections empilées
        self.stack = QStackedWidget()

        # Créer l'historique d'abord (ChatSection y ajoute des entrées)
        self.history_section = UserHistorySection()

        sections = [
            ChatSection(self.username, self.accessible_tables, self.status_bar,
                        self.history_section, db_conn=self.db_conn),
            UserDashboardSection(self.accessible_tables, db_conn=self.db_conn),
            UserTablesSection(self.accessible_tables, db_conn=self.db_conn),
            self.history_section,
        ]
        for sec in sections:
            if isinstance(sec, ChatSection):
                # ChatSection gère son propre scroll interne
                self.stack.addWidget(sec)
            else:
                scroll = QScrollArea(); scroll.setWidgetResizable(True)
                scroll.setWidget(sec)
                self.stack.addWidget(scroll)

        body.addWidget(self.stack)
        root.addLayout(body, stretch=1)

        # StatusBar
        root.addWidget(self.status_bar)

    def _switch(self, idx):
        self.stack.setCurrentIndex(idx)
        labels = ["Chat IA", "Tableau de bord", "Mes tables", "Historique"]
        self.status_bar.set_text(f"Section active : {labels[idx]}")

    def _do_logout(self):
        reply = QMessageBox.question(self, "Déconnexion", "Voulez-vous vous déconnecter ?",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        if reply == QMessageBox.StandardButton.Yes:
            self.hide()
            if self.on_logout: self.on_logout()
            else: self.close()


# ─────────────────────────────────────────────
#  Point d'entrée
# ─────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = UserView(username="Utilisateur", accessible_tables=["EMPLOYEES", "DEPARTMENTS", "PROJECTS"])
    window.show()
    sys.exit(app.exec())