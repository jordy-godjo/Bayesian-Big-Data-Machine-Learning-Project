"""
-----------------------------
03/04/2026
Membre qui travaille dessus : Belharrat Mohamed
Que fait le code ?
Fichier de rétro-compatibilité — réexporte les symboles de nl_translator.py.
Changement par rapport à la version précédente : /
-----------------------------
"""
# Rétro-compatibilité — le code de production a été déplacé dans nl_translator.py
# Les tests unitaires sont dans tests/test_nl_translator.py
from datax.ai.nl_translator import (  # noqa: F401
    OllamaClientBase,
    OllamaClient,
    MockOllamaClient,
    check_rbac,
    validate_sql_syntax,
    translate_nl_to_sql,
)
