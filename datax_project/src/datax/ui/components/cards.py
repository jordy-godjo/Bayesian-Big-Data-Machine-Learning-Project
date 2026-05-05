"""
DataX — Composants cartes et en-têtes
Widgets réutilisables pour les tableaux de bord.
"""

from PyQt6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QWidget, QLabel


# ─────────────────────────────────────────────
#  Carte simple (admin dashboard)
# ─────────────────────────────────────────────
def make_card(title: str, value: str, sub: str, value_color: str = "white") -> QFrame:
    """
    Crée une carte avec titre, grande valeur et sous-texte.
    value_color : "white", "green", "amber" ou "red"
    """
    card = QFrame()
    card.setObjectName("Card")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(4)

    t = QLabel(title)
    t.setObjectName("CardTitle")
    lay.addWidget(t)

    obj_name = {
        "white": "BigValue",
        "green": "BigValueGreen",
        "amber": "BigValueAmber",
        "red":   "BigValueRed",
    }.get(value_color, "BigValue")

    v = QLabel(value)
    v.setObjectName(obj_name)
    lay.addWidget(v)

    s = QLabel(sub)
    s.setObjectName("CardSub")
    lay.addWidget(s)
    return card


# ─────────────────────────────────────────────
#  En-tête de section
# ─────────────────────────────────────────────
def section_header(title: str, sub: str = "") -> QWidget:
    """Crée un en-tête de section avec titre et sous-titre optionnel."""
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 8)
    lay.setSpacing(2)

    t = QLabel(title)
    t.setObjectName("SectionHeader")
    lay.addWidget(t)

    if sub:
        s = QLabel(sub)
        s.setObjectName("SectionSub")
        lay.addWidget(s)
    return w


# ─────────────────────────────────────────────
#  Carte KPI (management)
# ─────────────────────────────────────────────
def make_kpi_card(value: str, label: str, color: str,
                  delta: str = None, sub: str = None,
                  delta_positive: bool = True) -> QFrame:
    """
    Crée une carte KPI avec trait de couleur, valeur, label, delta et sous-texte.
    """
    card = QFrame()
    card.setObjectName("KpiCard")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(18, 16, 18, 16)
    lay.setSpacing(4)

    top_bar = QFrame()
    top_bar.setFixedHeight(3)
    top_bar.setStyleSheet(f"background-color: {color}; border-radius: 2px;")
    lay.addWidget(top_bar)
    lay.addSpacing(6)

    v = QLabel(value)
    v.setStyleSheet(f"color: {color}; font-size: 28px; font-weight: bold;")
    lay.addWidget(v)

    k = QLabel(label)
    k.setObjectName("KpiLabel")
    lay.addWidget(k)

    if delta:
        d = QLabel(delta)
        col = "#10B981" if delta_positive else "#EF4444"
        d.setStyleSheet(f"color: {col}; font-size: 11px;")
        lay.addWidget(d)

    if sub:
        s = QLabel(sub)
        s.setObjectName("KpiSub")
        lay.addWidget(s)

    return card


# ─────────────────────────────────────────────
#  Titre de section compact
# ─────────────────────────────────────────────
def make_section_title(text: str, color: str = None) -> QLabel:
    """Label compact pour titre de section. Si color est donné, la couleur est personnalisée."""
    lbl = QLabel(text)
    lbl.setObjectName("SectionTitle")
    if color:
        lbl.setStyleSheet(f"color: {color}; font-size: 11px; font-weight: bold;")
    return lbl


# ─────────────────────────────────────────────
#  Séparateur horizontal
# ─────────────────────────────────────────────
def make_separator() -> QFrame:
    """Ligne horizontale fine de séparation."""
    f = QFrame()
    f.setFixedHeight(1)
    f.setStyleSheet("background-color: #1E3448;")
    return f
