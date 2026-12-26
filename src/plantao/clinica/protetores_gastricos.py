"""IBP e anti-H2, com as marcas: a lista única de quem vai em PROFILAXIA (LAMG) e de quem conta como duplicidade."""

import re

IBP = {
    "pantoprazol": ["pantozol"],
    "omeprazol": ["losec"],
    "esomeprazol": ["nexium"],
    "lansoprazol": [],
    "dexlansoprazol": ["dexilant"],
    "rabeprazol": ["pariet"],
}
ANTI_H2: dict[str, list[str]] = {
    "cimetidina": ["tagamet"],
    "famotidina": [],
    "ranitidina": ["antak"],
}

_NOMES = [nome for drogas in (IBP, ANTI_H2) for generico, marcas in drogas.items() for nome in (generico, *marcas)]
IBP_OU_ANTI_H2 = re.compile(rf"\b({'|'.join(_NOMES)})\b", re.I)
