import json


class ResultFormatter:
    """
    Classe chargée de transformer les résultats bruts de la base de données
    en formats structurés et exploitables par l'interface.
    """

    def format_to_json(self, data: any) -> dict:
        """
        Transforme une structure de données (liste, tuple) en dictionnaire type JSON.

        Args:
            data: Les données brutes récupérées depuis Oracle.

        Returns:
            dict: Les données formatées.
        """
        # Si la donnée est déjà un dictionnaire, on le renvoie tel quel
        if isinstance(data, dict):
            return data

        # Si c'est une liste de résultats (cas classique d'un SELECT)
        return {"results": data, "count": len(data) if hasattr(data, '__len__') else 1}