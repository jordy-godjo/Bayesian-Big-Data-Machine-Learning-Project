"""
DataX — Fichier Principal (Root)
Ce fichier transfère l'exécution au launcher situé dans le dossier UI.
"""

import os
import runpy
import sys

if __name__ == "__main__":
    # Détecte le dossier actuel (src/datax)
    current_dir = os.path.dirname(os.path.abspath(__file__))
    
    # on ajoute manuellement le dossier 'ui' au sys.path 
    # car runpy ne le fait pas par défaut ! C'est ce qui manquait pour trouver "login_"
    ui_dir = os.path.join(current_dir, "ui")
    sys.path.insert(0, ui_dir)
    
    # Chemin vers ui/launcher.py
    launcher_path = os.path.join(ui_dir, "launcher.py")
    
    # Exécute le launcher de l'UI comme programme principal
    runpy.run_path(launcher_path, run_name="__main__")
