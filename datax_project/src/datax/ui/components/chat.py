"""
DataX — Composants Chat IA réutilisables
Bulles de conversation (utilisateur, IA, chargement) + ChatSection.
Utilisé par user_view.py et management_view.py.
"""

import datetime
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QScrollArea
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal

PAGE_SIZE = 30

from components.ai_worker import AIWorker


# ─────────────────────────────────────────────
#  Bulle utilisateur
# ─────────────────────────────────────────────
class UserBubble(QFrame):
    def __init__(self, text: str, timestamp: str):
        super().__init__()
        layout = QVBoxLayout(self); layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(4)

        row = QHBoxLayout(); row.addStretch()
        bubble = QFrame(); bubble.setObjectName("BubbleUser")
        b_layout = QVBoxLayout(bubble); b_layout.setContentsMargins(14, 10, 14, 10)
        msg = QLabel(text); msg.setObjectName("BubbleUserText")
        msg.setWordWrap(True); msg.setMaximumWidth(480); b_layout.addWidget(msg)
        row.addWidget(bubble); layout.addLayout(row)

        ts_row = QHBoxLayout(); ts_row.addStretch()
        ts = QLabel(f"Vous  ·  {timestamp}"); ts.setObjectName("MetaText")
        ts_row.addWidget(ts); layout.addLayout(ts_row)


# ─────────────────────────────────────────────
#  Bulle IA
# ─────────────────────────────────────────────
class AIBubble(QFrame):
    def __init__(self, sql: str, explication: str, results: list,
                 complexity: str, timestamp: str, duration: str):
        super().__init__()
        self._all_rows  = results[1:] if results and len(results) > 1 else []
        self._headers   = results[0]  if results else []
        self._displayed = 0
        self._rows_layout = None
        self._load_btn    = None

        layout = QVBoxLayout(self); layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(6)

        header_row = QHBoxLayout()
        ai_label = QLabel("● Assistant IA")
        ai_label.setStyleSheet("color: #0EA5C9; font-size: 12px; font-weight: bold;")
        header_row.addWidget(ai_label); header_row.addStretch()
        layout.addLayout(header_row)

        bubble = QFrame(); bubble.setObjectName("BubbleAI")
        b_layout = QVBoxLayout(bubble); b_layout.setContentsMargins(14, 12, 14, 12); b_layout.setSpacing(10)

        badge_row = QHBoxLayout()
        badge = QLabel(f"✓  Requête exécutée avec succès · {duration}")
        badge.setStyleSheet("color: #10B981; font-size: 11px; font-weight: bold; "
                           "background-color: #0D2137; border-radius: 6px; padding: 3px 8px;")
        badge_row.addWidget(badge); badge_row.addStretch()
        b_layout.addLayout(badge_row)

        if sql:
            sql_block = QFrame(); sql_block.setObjectName("SQLBlock")
            sql_layout = QVBoxLayout(sql_block); sql_layout.setContentsMargins(12, 10, 12, 10); sql_layout.setSpacing(4)
            sql_text = QLabel(sql); sql_text.setObjectName("SQLText"); sql_text.setWordWrap(True)
            sql_layout.addWidget(sql_text); b_layout.addWidget(sql_block)

        if explication:
            expl = QLabel(explication); expl.setObjectName("BubbleAIText")
            expl.setWordWrap(True); b_layout.addWidget(expl)

        if self._all_rows:
            result_frame = QFrame(); result_frame.setObjectName("ResultTable")
            result_layout = QVBoxLayout(result_frame)
            result_layout.setContentsMargins(0, 0, 0, 0); result_layout.setSpacing(0)

            # En-têtes
            header_row_w = QHBoxLayout()
            header_row_w.setContentsMargins(0, 0, 0, 0); header_row_w.setSpacing(0)
            for h in self._headers:
                lbl = QLabel(h); lbl.setObjectName("ResultHeader"); lbl.setFixedHeight(26)
                header_row_w.addWidget(lbl)
            result_layout.addLayout(header_row_w)

            # Conteneur de lignes (les pages sont ajoutées ici)
            rows_widget = QWidget()
            self._rows_layout = QVBoxLayout(rows_widget)
            self._rows_layout.setContentsMargins(0, 0, 0, 0); self._rows_layout.setSpacing(0)
            result_layout.addWidget(rows_widget)

            # Bouton "Charger plus"
            self._load_btn = QPushButton()
            self._load_btn.setStyleSheet(
                "QPushButton { background-color: #0D2137; color: #0EA5C9; border: none; "
                "border-top: 1px solid #1E3448; padding: 6px; font-size: 11px; } "
                "QPushButton:hover { background-color: #132030; }"
            )
            self._load_btn.clicked.connect(self._load_more)
            result_layout.addWidget(self._load_btn)

            total = len(self._all_rows)
            footer = QLabel(f"  {total} résultat{'s' if total > 1 else ''}  ·  {timestamp}")
            footer.setStyleSheet("color: #4A7A9B; font-size: 10px; padding: 4px 8px;")
            result_layout.addWidget(footer)
            b_layout.addWidget(result_frame)

            # Afficher la première page
            self._load_more()

        cplx_row = QHBoxLayout()
        cplx = QLabel(f"● {complexity}")
        cplx.setStyleSheet("color: #10B981; font-size: 11px; "
                          "background-color: #0A1628; border-radius: 6px; padding: 2px 8px;")
        cplx_row.addWidget(cplx); cplx_row.addStretch()
        b_layout.addLayout(cplx_row)

        layout.addWidget(bubble)
        ts_row = QHBoxLayout()
        ts = QLabel(f"Assistant IA  ·  {timestamp}"); ts.setObjectName("MetaText")
        ts_row.addWidget(ts); ts_row.addStretch()
        layout.addLayout(ts_row)

    def _load_more(self):
        start = self._displayed
        end   = min(start + PAGE_SIZE, len(self._all_rows))
        for i, row_data in enumerate(self._all_rows[start:end], start=start):
            row_widget = QWidget()
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0); row_layout.setSpacing(0)
            for cell in row_data:
                obj = "ResultRowAlt" if i % 2 == 1 else "ResultRow"
                lbl = QLabel(cell); lbl.setObjectName(obj); lbl.setFixedHeight(24)
                row_layout.addWidget(lbl)
            self._rows_layout.addWidget(row_widget)
        self._displayed = end

        remaining = len(self._all_rows) - self._displayed
        if remaining > 0:
            self._load_btn.setText(
                f"▼  Charger {min(PAGE_SIZE, remaining)} ligne(s) de plus  ({remaining} restante(s))"
            )
            self._load_btn.setVisible(True)
        else:
            self._load_btn.setVisible(False)


# ─────────────────────────────────────────────
#  Bulle de chargement
# ─────────────────────────────────────────────
class LoadingBubble(QFrame):
    def __init__(self):
        super().__init__()
        layout = QHBoxLayout(self); layout.setContentsMargins(0, 4, 0, 4)
        self.label = QLabel("● Assistant IA  —  Analyse en cours...")
        self.label.setStyleSheet("color: #0EA5C9; font-size: 12px;")
        layout.addWidget(self.label); layout.addStretch()
        self._dots = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(400)

    def _animate(self):
        self._dots = (self._dots + 1) % 4
        self.label.setText("● Assistant IA  —  Analyse en cours" + "." * self._dots)

    def stop(self):
        self._timer.stop()


# ─────────────────────────────────────────────
#  Section Chat IA complète (réutilisable)
# ─────────────────────────────────────────────
class ChatSection(QWidget):
    """
    Section chat NL→SQL complète. Peut être intégrée dans n'importe quelle vue.

    Args:
        username          : Nom de l'utilisateur.
        accessible_tables : Liste des tables Oracle accessibles.
        status_bar        : Instance AppStatusBar pour les messages de statut.
        history_section   : Optionnel — section historique pour logger les requêtes.
        db_conn           : Optionnel — DatabaseConnection pour l'IA réelle.
        ai_ctrl           : Optionnel — AIModuleController déjà initialisé.
    """
    query_completed = pyqtSignal(bool, int)  # (succès, durée_ms) — pour les stats IA

    def __init__(self, username, accessible_tables, status_bar,
                 history_section=None, db_conn=None, ai_ctrl=None):
        super().__init__()
        self.username = username
        self.accessible_tables = accessible_tables
        self.status_bar = status_bar
        self.history_section = history_section
        self._db_conn = db_conn
        self._ai_ctrl = ai_ctrl
        self._loading_bubble = None
        
        # Initialisation unique du contrôleur IA pour tout le cycle de vie du chat
        # afin de préserver l'historique de la conversation et éviter un cold-start
        if self._ai_ctrl is None and self._db_conn is not None:
            from datax.ai.AIModuleController import AIModuleController
            self._ai_ctrl = AIModuleController(self._db_conn, ollama_model="llama3.1:8b")
            
            # --- MONKEY PATCH ---
            from datax.ai.test_nl_translator import check_rbac, validate_sql_syntax
            class SafeInspector:
                def __init__(self, rbac_config):
                    self.rbac = rbac_config
                def inspect(self, sql):
                    import re
                    sql_for_rbac = re.sub(r'(?i)admin_dataX\.', '', sql)
                    return {
                        "syntax": validate_sql_syntax(sql),
                        "rbac": check_rbac(sql_for_rbac, self.rbac),
                    }
            rbac_config = self._ai_ctrl._build_rbac(self._db_conn)
            self._ai_ctrl.session._inspector = SafeInspector(rbac_config)
        self._ai_worker = None
        self._start_time = None

        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)

        # Header du chat
        chat_header = QFrame()
        chat_header.setStyleSheet("background-color: #0D2137; border-bottom: 1px solid #1E3448;")
        chat_header.setFixedHeight(44)
        ch_layout = QHBoxLayout(chat_header); ch_layout.setContentsMargins(20, 0, 20, 0)

        ch_title = QLabel("● Assistant IA — Oracle 26ai")
        ch_title.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: bold;")
        ch_layout.addWidget(ch_title); ch_layout.addStretch()

        # Info d'accès (tronquée si trop de tables)
        tables_str = ', '.join(accessible_tables[:5])
        if len(accessible_tables) > 5:
            tables_str += f" (+{len(accessible_tables) - 5})"
        access_info = QLabel(f"Accès : {tables_str}. Requêtes filtrées selon vos droits.")
        access_info.setStyleSheet("color: #4A7A9B; font-size: 11px;")
        ch_layout.addWidget(access_info)
        lay.addWidget(chat_header)

        # Scroll du chat
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.chat_widget = QWidget()
        self.chat_layout = QVBoxLayout(self.chat_widget)
        self.chat_layout.setContentsMargins(24, 20, 24, 20); self.chat_layout.setSpacing(16)
        self.chat_layout.addStretch()
        self.scroll_area.setWidget(self.chat_widget)
        lay.addWidget(self.scroll_area, stretch=1)

        # Barre de saisie
        input_bar = QFrame(); input_bar.setObjectName("InputBar"); input_bar.setFixedHeight(68)
        ib_layout = QHBoxLayout(input_bar); ib_layout.setContentsMargins(20, 12, 20, 12); ib_layout.setSpacing(10)

        self.chat_input = QLineEdit(); self.chat_input.setObjectName("ChatInput")
        self.chat_input.setPlaceholderText("Posez votre question en français... ex: \"Montre-moi les films les mieux notés\"")
        self.chat_input.setFixedHeight(44); self.chat_input.returnPressed.connect(self._send_message)
        ib_layout.addWidget(self.chat_input)

        self.clear_btn = QPushButton("Effacer"); self.clear_btn.setObjectName("ClearButton")
        self.clear_btn.setFixedHeight(44); self.clear_btn.clicked.connect(self._clear_chat)
        ib_layout.addWidget(self.clear_btn)

        self.send_btn = QPushButton("Envoyer ▶"); self.send_btn.setObjectName("SendButton")
        self.send_btn.setFixedHeight(44); self.send_btn.clicked.connect(self._send_message)
        ib_layout.addWidget(self.send_btn)

        lay.addWidget(input_bar)

        # Message de bienvenue
        self._add_welcome_message()

    def _add_welcome_message(self):
        welcome = QFrame(); welcome.setStyleSheet("background-color: transparent;")
        w_layout = QVBoxLayout(welcome); w_layout.setContentsMargins(0, 0, 0, 0); w_layout.setSpacing(6)

        ai_label = QLabel("● Assistant IA")
        ai_label.setStyleSheet("color: #0EA5C9; font-size: 12px; font-weight: bold;")
        w_layout.addWidget(ai_label)

        bubble = QFrame(); bubble.setObjectName("BubbleAI")
        b_layout = QVBoxLayout(bubble); b_layout.setContentsMargins(16, 14, 16, 14); b_layout.setSpacing(8)

        msg = QLabel(f"Bonjour {self.username} ! Posez-moi vos questions sur les données en français.\n"
                     f"Exemple : \"Donne-moi la liste des films les mieux notés\"")
        msg.setObjectName("BubbleAIText"); msg.setWordWrap(True); b_layout.addWidget(msg)

        tables_str = "  ·  ".join([f"▸ {t}" for t in self.accessible_tables])
        tables_lbl = QLabel(tables_str)
        tables_lbl.setStyleSheet("color: #4A7A9B; font-size: 11px;")
        tables_lbl.setWordWrap(True)
        b_layout.addWidget(tables_lbl)

        w_layout.addWidget(bubble)
        self._insert_widget(welcome)

    def _send_message(self):
        text = self.chat_input.text().strip()
        if not text or self._ai_worker is not None: return
        self.chat_input.clear(); self.send_btn.setEnabled(False)
        self.status_bar.set_text("Assistant IA en cours de traitement...")

        now = datetime.datetime.now().strftime("%H:%M")
        self._insert_widget(UserBubble(text, now))

        self._loading_bubble = LoadingBubble()
        self._insert_widget(self._loading_bubble)

        if self.history_section:
            self.history_section.add_entry(text)

        import time
        self._start_time = time.time()

        self._ai_worker = AIWorker(text, self.username, db_conn=self._db_conn, ai_ctrl=self._ai_ctrl)
        self._ai_worker.result_ready.connect(self._on_ai_result)
        self._ai_worker.error_occurred.connect(self._on_ai_error)
        self._ai_worker.start()

    def _on_ai_result(self, sql: str, explication: str, results: list, complexity: str):
        import time
        duration_ms = int((time.time() - self._start_time) * 1000)

        if self._loading_bubble:
            self._loading_bubble.stop()
            self._remove_widget(self._loading_bubble)
            self._loading_bubble = None

        now = datetime.datetime.now().strftime("%H:%M")
        bubble = AIBubble(sql, explication, results, complexity, now, f"{duration_ms}ms")
        self._insert_widget(bubble)

        self._ai_worker = None; self.send_btn.setEnabled(True)
        self.status_bar.set_text(f"Requête exécutée en {duration_ms}ms · {now}")
        self.query_completed.emit(True, duration_ms)
        self._scroll_to_bottom()

    def _insert_widget(self, widget):
        count = self.chat_layout.count()
        self.chat_layout.insertWidget(count - 1, widget)
        self._scroll_to_bottom()

    def _remove_widget(self, widget):
        self.chat_layout.removeWidget(widget); widget.deleteLater()

    def _scroll_to_bottom(self):
        QTimer.singleShot(50, lambda: self.scroll_area.verticalScrollBar().setValue(
            self.scroll_area.verticalScrollBar().maximum()))

    def _clear_chat(self):
        while self.chat_layout.count() > 1:
            item = self.chat_layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        self._add_welcome_message()
        self.status_bar.set_text("Chat effacé · Prêt")

    def _on_ai_error(self, error_msg: str):
        """Gère les erreurs du worker IA."""
        if self._loading_bubble:
            self._loading_bubble.stop()
            self._remove_widget(self._loading_bubble)
            self._loading_bubble = None
        self._ai_worker = None
        self.send_btn.setEnabled(True)
        self.status_bar.set_text(f"⚠ Erreur IA : {error_msg[:80]}")
        self.query_completed.emit(False, 0)
