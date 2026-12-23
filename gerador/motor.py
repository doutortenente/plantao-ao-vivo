# -*- coding: utf-8 -*-
"""motor.py — a interface do motor para o gerador e a esteira: `import motor`.

Só este arquivo sabe em que pasta o motor mora e em quantos arquivos ele se divide. O que não está aqui é
implementação dele; falta um nome, ele entra aqui sem "_" (tests/test_interface_motor.py cobra isso).

O plantão e o leito
  - preparar(plantao) -> (plantao, avisos): conta os dias de ATB e de UTI numa cópia. O plantão preparado se usa como o
    dict de sempre; preparar de novo devolve ele mesmo, com os mesmos avisos. Quem recebe um plantão prepara na
    entrada, sem perguntar se já está preparado. Quem muda uma data parte do plantão cru.
  - build(plantao) -> (texto da evolução, avisos): plantão cru ou preparado, dá o mesmo.
  - compute_leito(leito, meta) -> dict: as contas de um leito do plantão preparado (as seções da evolução, as células
    da grade, peso e altura do cabeçalho da ficha-cola, avisos).
  - compactar(linhas): as linhas de sinais vitais + balanço como a evolução imprime.
Data e hora da folha: ler_data, ler_hora, por_hora, chaves_fora_de_hora.
Vocabulário da folha: classify, AGREGADO, ORDEM_VITAIS.
Módulos: bic (bombas), labs (leitura de laudo) e peso (peso, idade e sexo). Neles, use só os nomes sem "_".
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "sasi-ingest-export" / "scripts"))
import bic  # noqa: E402,F401
import labs  # noqa: E402,F401
import peso  # noqa: E402,F401
from build_passagem import (AGREGADO, ORDEM_VITAIS, build, chaves_fora_de_hora, classify,  # noqa: E402,F401
                            compactar, compute_leito, ler_data, ler_hora, por_hora, preparar)
