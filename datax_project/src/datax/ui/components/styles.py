"""
DataX — Feuille de style QSS partagée
Contient tous les styles communs aux vues admin, management et utilisateur.
"""

BASE_QSS = """
/* ═══════════════════════════════════════════
   BASE
   ═══════════════════════════════════════════ */
QWidget {
    background-color: #0A1628;
    color: #F0F9FF;
    font-family: 'Segoe UI', Arial;
}

/* Labels et boutons : fond transparent pour hériter du parent
   (Topbar #0D2137, Navbar #060E1A, Cards #132030, etc.) */
QLabel, QPushButton {
    background: transparent;
}

/* Conteneurs : même fond que le thème, pas de bordure */
QScrollArea, QStackedWidget, QSplitter {
    background-color: #0A1628;
    border: none;
}

/* ═══════════════════════════════════════════
   TOPBAR
   ═══════════════════════════════════════════ */
QFrame#Topbar {
    background-color: #0D2137;
    border-bottom: 1px solid #1E3448;
}
QLabel#AppTitle {
    color: #FFFFFF;
    font-size: 16px;
    font-weight: bold;
}
QLabel#AppSub {
    color: #0EA5C9;
    font-size: 11px;
    font-style: italic;
}

/* ═══════════════════════════════════════════
   NAVBAR (menu latéral)
   ═══════════════════════════════════════════ */
QFrame#Navbar {
    background-color: #060E1A;
    border-right: 1px solid #1E3448;
}
QLabel#NavTitle {
    color: #3D566E;
    font-size: 10px;
    font-weight: bold;
}
QPushButton#NavBtn {
    background-color: transparent;
    color: #94A3B8;
    border: none;
    border-radius: 8px;
    text-align: left;
    padding: 10px 14px;
    font-size: 13px;
}
QPushButton#NavBtn:hover {
    background-color: #132030;
    color: #F0F9FF;
}
QPushButton#NavBtnActive {
    background-color: #1E3448;
    color: #FFFFFF;
    border: none;
    border-left: 3px solid #0891B2;
    border-radius: 0px;
    text-align: left;
    padding: 10px 14px;
    font-size: 13px;
    font-weight: bold;
}

/* ═══════════════════════════════════════════
   CARTES GÉNÉRIQUES
   ═══════════════════════════════════════════ */
QFrame#Card {
    background-color: #132030;
    border: 1px solid #1E3448;
    border-radius: 10px;
}
QLabel#CardTitle {
    color: #0EA5C9;
    font-size: 11px;
    font-weight: bold;
}
QLabel#BigValue    { color: #FFFFFF; font-size: 26px; font-weight: bold; }
QLabel#BigValueGreen { color: #10B981; font-size: 26px; font-weight: bold; }
QLabel#BigValueAmber { color: #F59E0B; font-size: 26px; font-weight: bold; }
QLabel#BigValueRed   { color: #EF4444; font-size: 26px; font-weight: bold; }
QLabel#CardSub { color: #4A7A9B; font-size: 11px; }

/* ═══════════════════════════════════════════
   CARTES KPI (management)
   ═══════════════════════════════════════════ */
QFrame#KpiCard {
    background-color: #132030;
    border: 1px solid #1E3448;
    border-radius: 12px;
}
QLabel#KpiValue { color: #FFFFFF; font-size: 28px; font-weight: bold; }
QLabel#KpiLabel { color: #94A3B8; font-size: 11px; }
QLabel#KpiDelta { font-size: 11px; }
QLabel#KpiSub   { color: #4A7A9B; font-size: 10px; }

/* Score de santé */
QFrame#HealthCard {
    background-color: #132030;
    border: 1px solid #1E3448;
    border-radius: 12px;
}
QLabel#HealthScore { color: #10B981; font-size: 52px; font-weight: bold; }
QLabel#HealthMax   { color: #4A7A9B; font-size: 22px; }
QLabel#HealthText  { color: #10B981; font-size: 13px; font-weight: bold; }

/* ═══════════════════════════════════════════
   EN-TÊTES DE SECTION
   ═══════════════════════════════════════════ */
QLabel#SectionHeader { color: #FFFFFF; font-size: 20px; font-weight: bold; }
QLabel#SectionSub    { color: #4A7A9B; font-size: 12px; }
QLabel#SectionTitle  { color: #0EA5C9; font-size: 11px; font-weight: bold; }

/* ═══════════════════════════════════════════
   BOUTONS
   ═══════════════════════════════════════════ */
QPushButton#BtnPrimary {
    background-color: #0891B2; color: #FFFFFF; border: none;
    border-radius: 8px; padding: 9px 18px; font-size: 13px; font-weight: bold;
}
QPushButton#BtnPrimary:hover { background-color: #0EA5C9; }
QPushButton#BtnPrimary:pressed { background-color: #065A82; }

QPushButton#BtnSuccess {
    background-color: #059669; color: #FFFFFF; border: none;
    border-radius: 8px; padding: 9px 18px; font-size: 13px; font-weight: bold;
}
QPushButton#BtnSuccess:hover { background-color: #10B981; }

QPushButton#BtnDanger {
    background-color: #DC2626; color: #FFFFFF; border: none;
    border-radius: 8px; padding: 9px 18px; font-size: 13px; font-weight: bold;
}
QPushButton#BtnDanger:hover { background-color: #EF4444; }

QPushButton#BtnGhost {
    background-color: transparent; color: #94A3B8;
    border: 1px solid #1E3448; border-radius: 8px; padding: 9px 18px; font-size: 13px;
}
QPushButton#BtnGhost:hover { border-color: #0891B2; color: #0EA5C9; }

QPushButton#BtnAmber {
    background-color: #D97706; color: #FFFFFF; border: none;
    border-radius: 8px; padding: 9px 18px; font-size: 13px; font-weight: bold;
}
QPushButton#BtnAmber:hover { background-color: #F59E0B; }

/* ═══════════════════════════════════════════
   CHAMPS DE SAISIE
   ═══════════════════════════════════════════ */
QLineEdit#Field {
    background-color: #0D2137; color: #F0F9FF;
    border: 1px solid #1E3448; border-radius: 8px;
    padding: 8px 12px; font-size: 13px;
}
QLineEdit#Field:focus { border: 1.5px solid #0891B2; }

QComboBox#Field {
    background-color: #0D2137; color: #F0F9FF;
    border: 1px solid #1E3448; border-radius: 8px;
    padding: 8px 12px; font-size: 13px;
}
QComboBox#Field::drop-down { border: none; }
QComboBox#Field QAbstractItemView {
    background-color: #132030; color: #F0F9FF;
    border: 1px solid #1E3448; selection-background-color: #0891B2;
}

/* ═══════════════════════════════════════════
   TABLEAUX
   ═══════════════════════════════════════════ */
QTableWidget {
    background-color: #0D2137; color: #F0F9FF;
    border: 1px solid #1E3448; border-radius: 8px;
    gridline-color: #1E3448; outline: none;
}
QTableWidget::item { padding: 6px 10px; }
QTableWidget::item:selected { background-color: #1E3448; color: #FFFFFF; }
QHeaderView::section {
    background-color: #132030; color: #0EA5C9;
    border: none; border-bottom: 1px solid #1E3448;
    padding: 6px 10px; font-weight: bold; font-size: 12px;
}

/* ═══════════════════════════════════════════
   CONSOLE SQL
   ═══════════════════════════════════════════ */
QTextEdit#SQLEditor {
    background-color: #060E1A; color: #22D3EE;
    border: 1px solid #1E3448; border-radius: 8px;
    font-family: 'Consolas', 'Courier New', monospace; font-size: 13px;
    padding: 10px;
}
QTextEdit#SQLResults {
    background-color: #060E1A; color: #94A3B8;
    border: 1px solid #1E3448; border-radius: 8px;
    font-family: 'Consolas', 'Courier New', monospace; font-size: 12px;
    padding: 10px;
}

/* ═══════════════════════════════════════════
   QUICK WINS
   ═══════════════════════════════════════════ */
QFrame#QWCard {
    background-color: #132030; border: 1px solid #1E3448; border-radius: 10px;
}
QFrame#QWCardApplied {
    background-color: #0A2010; border: 1px solid #059669; border-radius: 10px;
}

/* ═══════════════════════════════════════════
   CHAT
   ═══════════════════════════════════════════ */
QLineEdit#ChatInput {
    background-color: #132030; color: #F0F9FF;
    border: 1px solid #1E3448; border-radius: 20px;
    padding: 10px 18px; font-size: 13px;
}
QLineEdit#ChatInput:focus { border: 1.5px solid #0891B2; }

QPushButton#SendButton {
    background-color: #0891B2; color: #FFFFFF; border: none;
    border-radius: 20px; font-size: 13px; font-weight: bold; padding: 10px 22px;
}
QPushButton#SendButton:hover { background-color: #0EA5C9; }
QPushButton#SendButton:pressed { background-color: #065A82; }
QPushButton#SendButton:disabled { background-color: #1E3448; color: #4A7A9B; }

QPushButton#ClearButton {
    background-color: transparent; color: #4A7A9B;
    border: 1px solid #1E3448; border-radius: 20px;
    font-size: 12px; padding: 10px 16px;
}
QPushButton#ClearButton:hover { border-color: #0891B2; color: #0EA5C9; }

/* ═══════════════════════════════════════════
   HISTORIQUE SQL
   ═══════════════════════════════════════════ */
QListWidget#HistList {
    background-color: #060E1A; border: 1px solid #1E3448;
    border-radius: 8px; color: #94A3B8; font-size: 11px; outline: none;
}
QListWidget#HistList::item { padding: 5px 8px; }
QListWidget#HistList::item:hover { background-color: #132030; color: #F0F9FF; }
QListWidget#HistList::item:selected { background-color: #1E3448; color: #0EA5C9; }

/* ═══════════════════════════════════════════
   ALERTES
   ═══════════════════════════════════════════ */
QFrame#AlertDanger  { background-color: #1A0D0D; border: 1px solid #7F1D1D; border-radius: 10px; }
QFrame#AlertWarning { background-color: #1A1100; border: 1px solid #78350F; border-radius: 10px; }
QFrame#AlertSuccess { background-color: #0D1A0D; border: 1px solid #14532D; border-radius: 10px; }
QFrame#AlertInfo    { background-color: #0A1520; border: 1px solid #1E3A5F; border-radius: 10px; }

/* ═══════════════════════════════════════════
   BARRES DE PROGRESSION
   ═══════════════════════════════════════════ */
QProgressBar {
    background-color: #0D2137; border: none; border-radius: 4px;
    height: 8px; text-align: center;
}
QProgressBar::chunk { border-radius: 4px; }

QFrame#PerfBar {
    background-color: #132030; border-radius: 6px;
}

/* ═══════════════════════════════════════════
   PANNEAU GAUCHE (user_view)
   ═══════════════════════════════════════════ */
QFrame#LeftPanel {
    background-color: #0D2137;
    border-right: 1px solid #1E3448;
}
QFrame#StatusCard {
    background-color: #132030;
    border: 1px solid #1E3448;
    border-radius: 10px;
}
QLabel#StatusValue { color: #FFFFFF; font-size: 18px; font-weight: bold; }
QLabel#StatusKey   { color: #94A3B8; font-size: 10px; }

QListWidget#TableList {
    background-color: #0D2137; border: 1px solid #1E3448;
    border-radius: 8px; color: #94A3B8; font-size: 12px; outline: none;
}
QListWidget#TableList::item { padding: 5px 8px; border-radius: 4px; }
QListWidget#TableList::item:hover { background-color: #132030; color: #F0F9FF; }

QListWidget#HistoryList {
    background-color: #0D2137; border: 1px solid #1E3448;
    border-radius: 8px; color: #94A3B8; font-size: 11px; outline: none;
}
QListWidget#HistoryList::item { padding: 5px 8px; border-radius: 4px; }
QListWidget#HistoryList::item:hover { background-color: #132030; color: #F0F9FF; }
QListWidget#HistoryList::item:selected { background-color: #1E3448; color: #0EA5C9; }

/* ═══════════════════════════════════════════
   BULLES CHAT (user_view)
   ═══════════════════════════════════════════ */
QFrame#BubbleUser {
    background-color: #0891B2; border-radius: 12px; border-bottom-right-radius: 3px;
}
QLabel#BubbleUserText { color: #FFFFFF; font-size: 13px; }

QFrame#BubbleAI {
    background-color: #132030; border: 1px solid #1E3448;
    border-radius: 12px; border-bottom-left-radius: 3px;
}
QLabel#BubbleAIText { color: #F0F9FF; font-size: 13px; }

QFrame#SQLBlock {
    background-color: #0D2137; border: 1px solid #0891B2; border-radius: 8px;
}
QLabel#SQLText {
    color: #22D3EE; font-size: 12px;
    font-family: 'Consolas', 'Courier New', monospace;
}
QLabel#MetaText { color: #94A3B8; font-size: 11px; }

QFrame#ResultTable {
    background-color: #0D2137; border: 1px solid #1E3448; border-radius: 8px;
}
QLabel#ResultHeader {
    background-color: #1E3448; color: #0EA5C9;
    font-size: 11px; font-weight: bold; padding: 4px 8px;
}
QLabel#ResultRow    { color: #94A3B8; font-size: 11px; padding: 3px 8px; }
QLabel#ResultRowAlt { background-color: #132030; color: #94A3B8; font-size: 11px; padding: 3px 8px; }

QFrame#InputBar {
    background-color: #0D2137; border-top: 1px solid #1E3448;
}

/* ═══════════════════════════════════════════
   BARRE DE STATUT (bas)
   ═══════════════════════════════════════════ */
QFrame#StatusBar {
    background-color: #060E1A;
    border-top: 1px solid #1E3448;
}
QLabel#StatusTxt { color: #3D566E; font-size: 10px; }

/* ═══════════════════════════════════════════
   SCROLLBAR
   ═══════════════════════════════════════════ */
QScrollBar:vertical {
    background: #060E1A; width: 6px; border-radius: 3px;
}
QScrollBar::handle:vertical {
    background: #1E3448; border-radius: 3px; min-height: 20px;
}
QScrollBar::handle:vertical:hover { background: #0891B2; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }

/* ═══════════════════════════════════════════
   SPLITTER
   ═══════════════════════════════════════════ */
QSplitter::handle { background-color: #1E3448; width: 1px; }
"""

# --- COULEURS THÉMATIQUES DATAX ---
DATAX_COLORS = {
    "green":  "#10B981",
    "amber":  "#F59E0B",
    "red":    "#EF4444",
    "blue":   "#0EA5C9",
    "bg_dark": "#1E3448", # La couleur des bordures/fonds de barre
}

def get_status_color(percent):
    """Retourne la couleur Hexa selon le pourcentage"""
    if percent < 40: return DATAX_COLORS["green"]
    if percent < 75: return DATAX_COLORS["amber"]
    return DATAX_COLORS["red"]

def get_status_name(percent):
    """Retourne le nom (pour make_card) selon le pourcentage"""
    if percent < 40: return "white" # ou "green" si tu veux que le texte soit vert aussi
    if percent < 75: return "amber"
    return "red"