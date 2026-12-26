"""Texto em minúsculas e sem acento, para comparar nomes escritos de jeitos diferentes."""

import unicodedata


def sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFD", texto.lower())
    return "".join(letra for letra in decomposto if unicodedata.category(letra) != "Mn")
