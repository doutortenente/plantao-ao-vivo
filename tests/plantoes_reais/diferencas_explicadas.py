"""Diferença entre o gerado e o que foi entregue: só passa a que está registrada, com o tipo e a causa.

O registro é um JSON fora do git, ao lado do plantão: uma lista de {leito, gerado, entregue, tipo, causa}. `gerado` e
`entregue` são a linha de cada lado, vazia no lado em que ela não existe. Cada entrada vale para uma ocorrência só.
"""

import json
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from itertools import groupby
from pathlib import Path

# "entrada": leitura da folha, edição do médico à mão, redação no JSON. "formato-do-entregue": o documento que saiu tem
# outro formato que o do gerador, que segue docs/formato-dos-documentos.md.
TIPOS = ("entrada", "formato-do-entregue")
LADOS = ("gerado", "entregue")

Diferenca = tuple[str, str, str]  # leito, lado, linha


@dataclass(frozen=True)
class Toleradas:
    """As entradas usadas na sessão, para o resumo no fim do pytest."""

    usadas: set[tuple[str, str, str, int]] = field(default_factory=set)  # documento, leito, tipo, nº da entrada

    def resumo(self) -> Iterator[str]:
        contagem = Counter((documento, leito, tipo) for documento, leito, tipo, _ in self.usadas)
        for (documento, leito), do_leito in groupby(sorted(contagem), key=lambda chave: chave[:2]):
            tipos = ", ".join(f"{contagem[chave]} {chave[2]}" for chave in do_leito)
            yield f"{documento}, {leito if leito == 'todos' else f'leito {leito}'}: {tipos}"


def linhas_diferentes(leito: str, geradas: Sequence[str], entregues: Sequence[str]) -> list[Diferenca]:
    """O que não casa, na ordem do documento: linha trocada de lugar ou repetida também conta."""
    blocos = SequenceMatcher(None, geradas, entregues, autojunk=False).get_opcodes()
    return [
        diferenca
        for tipo, i, j, m, n in blocos
        if tipo != "equal"
        for diferenca in [
            *((leito, "gerado", linha) for linha in geradas[i:j]),
            *((leito, "entregue", linha) for linha in entregues[m:n]),
        ]
    ]


def sem_explicacao(achadas: Iterable[Diferenca], registro: Path, documento: str, toleradas: Toleradas) -> list[str]:
    """As que não estão no registro; as que estão entram na contagem de `documento` em `toleradas`."""
    entradas = json.loads(registro.read_text(encoding="utf-8"))
    assert [e for e in entradas if e["tipo"] not in TIPOS or not e["causa"]] == [], "entrada sem tipo ou sem causa"
    livres: dict[Diferenca, list[int]] = {}
    for numero, entrada in enumerate(entradas):
        for lado in LADOS:
            livres.setdefault((entrada["leito"], lado, entrada[lado]), []).append(numero)
    sobraram = []
    for leito, lado, linha in achadas:
        if numeros := livres.get((leito, lado, linha)):
            numero = numeros.pop(0)
            toleradas.usadas.add((documento, leito, entradas[numero]["tipo"], numero))
        else:
            sobraram.append(f"{leito} só no {lado}: {linha}")
    return sobraram
