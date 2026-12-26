"""Texto em minúsculas e sem acento, para comparar nomes."""

from plantao.texto_sem_acento import sem_acento


def test_sem_acento_e_minusculo():
    assert sem_acento("SEDAÇÃO por Diálise") == "sedacao por dialise"
