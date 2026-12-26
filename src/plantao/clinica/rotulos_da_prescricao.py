"""Rótulos da prescrição que não são sistemas: SN (se necessário), ACM (a critério médico) e SUSPENSOS.

- rotulo_padrao(escrito): o rótulo em maiúsculas; "Suspenso", "SUSPENSAS" e outras variantes viram SUSPENSOS.
- ESCRITO_ACM: "ACM" ou "a critério médico" no texto de um item.
"""

import re

SN = "SN"
ACM = "ACM"
SUSPENSOS = "SUSPENSOS"
PROFILAXIA = "PROFILAXIA"
ROTULOS_FORA_DOS_SISTEMAS = (SN, ACM, SUSPENSOS)

ESCRITO_ACM = re.compile(r"\bACM\b|a crit[ée]rio m[ée]dico", re.I)


def rotulo_padrao(escrito: str) -> str:
    rotulo = escrito.strip().upper()
    return SUSPENSOS if rotulo.startswith("SUSPENS") else rotulo
