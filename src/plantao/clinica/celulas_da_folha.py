"""Células da folha de controle: o que os outros módulos de clinica/ usam para ler a série e escrever a medida.

- celulas_da_serie(serie), horas_da_serie(serie): células em ordem e horas (0 a 23) de uma série; lista não tem hora.
- ler_ml(celula): volume em ml ("1.450" é mil quatrocentos e cinquenta) ou None se ilegível.
- ler_medida(texto): número exato ("1,4") ou None; "< 0,2" não é medida exata.
- escrever_medida(valor): "1.450", "217,5"; None dá "?".
- arredondar(valor, casas): meio para cima, como o app das calculadoras.
- sem_acento(texto): minúsculo e sem acento, para comparar nomes.
"""

import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal

from plantao.contrato_do_plantao import Celula, Serie
from plantao.numeros_e_datas import escrever_numero, hora_da_folha, ler_numero


def celulas_da_serie(serie: Serie) -> list[Celula]:
    leituras = serie.values() if isinstance(serie, dict) else serie
    return [celula for leitura in leituras for celula in (leitura if isinstance(leitura, list) else [leitura])]


def horas_da_serie(serie: object) -> list[int]:
    if not isinstance(serie, dict):
        return []
    return [hora for chave in serie if (hora := hora_da_folha(chave)) is not None]


def ler_ml(celula: Celula | None) -> float | None:
    volume = ler_numero(celula, ponto_e_milhar=True)
    return None if volume is None else float(volume)


def ler_medida(celula: Celula) -> float | None:
    if isinstance(celula, str) and re.search(r"[<>\s]", celula.strip()):
        return None
    medida = ler_numero(celula)
    return None if medida is None else float(medida)


def escrever_medida(valor: float | None) -> str:
    """Inteiro sem casa decimal; quebrado com uma ("4,04" sai "4,0")."""
    casas = 0 if valor is None or float(valor).is_integer() else 1
    return escrever_numero(valor, casas_minimas=casas, casas_maximas=casas, meio_para_cima=False)


def arredondar(valor: float, casas: int) -> float:
    return float(Decimal(valor).quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP))


def sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFD", texto.lower())
    return "".join(letra for letra in decomposto if unicodedata.category(letra) != "Mn")
