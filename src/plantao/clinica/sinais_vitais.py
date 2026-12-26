"""Sinais vitais: Máx - Mín, flags por limiar, Dx e suporte de O2.

- resumir_vital(nome, vital): recebe a série (ou o AgregadoDoVital) de um vital; devolve ResumoDoVital, com
  `valor` pronto ("132 - 88"; Dx, "212 / 168 / 140"), `flags` ("[2x < 65]") e `avisos` para o Conferir.
- em_ventilacao_mecanica(sup_o2): True em VM; é o que pede peso predito e VC alvo.
- suporte_em_linha_propria(sup_o2): True em VM, VNI, BiPAP e CPAP, que saem na linha "Sup O2:"; o resto (AA, cateter,
  máscara, CNAF) vai entre parênteses no SpO2.
- LIMIARES, UNIDADES e ORDEM_VITAIS: as tabelas da folha.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from plantao.clinica.celulas_da_folha import celulas_da_serie, escrever_medida
from plantao.contrato_do_plantao import AgregadoDoVital, Celula, NomeDoVital, Serie
from plantao.numeros_e_datas import ABAIXO_OU_ACIMA, escrever_numero, hora_da_folha, ler_numero


@dataclass(frozen=True)
class Limiar:
    sinal: str
    referencia: float

    @property
    def rotulo(self) -> str:
        return f"{self.sinal} {escrever_numero(self.referencia)}"

    def ultrapassado_por(self, valor: float | None) -> bool:
        """Desigualdade estrita: no limiar exato não há flag."""
        if valor is None:
            return False
        return valor < self.referencia if self.sinal == "<" else valor > self.referencia


LIMIARES: dict[NomeDoVital, tuple[Limiar, ...]] = {
    "PAS": (Limiar("<", 90),),
    "PAD": (Limiar("<", 50),),
    "PAM": (Limiar("<", 65),),
    "FC": (Limiar(">", 100),),
    "FR": (Limiar(">", 20),),
    "SpO2": (Limiar("<", 92),),
    "TAX": (Limiar("<", 35.5), Limiar(">", 37.8)),
    "Dx": (Limiar(">", 180), Limiar("<", 70)),
}
UNIDADES: dict[NomeDoVital, str] = {
    "PAS": "mmHg", "PAD": "mmHg", "PAM": "mmHg", "FC": "bpm", "FR": "rpm", "SpO2": "%", "TAX": "ºC", "Dx": "mg/dl",
}  # fmt: skip
ORDEM_VITAIS: tuple[NomeDoVital, ...] = ("PAS", "PAD", "PAM", "FC", "FR", "SpO2", "TAX", "Dx")

VENTILACAO_MECANICA = re.compile(r"\bVM\b|ventila|TQT.*(PCV|VCV|PSV)|IOT", re.I)
VENTILACAO_NAO_INVASIVA = re.compile(r"\b(VNI|BiPAP|CPAP)\b", re.I)


@dataclass(frozen=True)
class ResumoDoVital:
    nome: NomeDoVital
    maximo: str = "?"
    minimo: str = "?"
    flags: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    glicemias: list[str] = field(default_factory=list)  # só no Dx com série: todas, da maior para a menor

    @property
    def valor(self) -> str:
        if self.nome == "Dx":
            return " / ".join(self.glicemias or [self.maximo, self.minimo])
        return f"{self.maximo} - {self.minimo}"


def resumir_vital(nome: NomeDoVital, vital: AgregadoDoVital | Serie) -> ResumoDoVital:
    if isinstance(vital, AgregadoDoVital):
        return _resumir_agregado(nome, vital)
    return _resumir_serie(nome, vital)


def em_ventilacao_mecanica(sup_o2: str | None) -> bool:
    return bool(VENTILACAO_MECANICA.search(sup_o2 or ""))


def suporte_em_linha_propria(sup_o2: str | None) -> bool:
    return em_ventilacao_mecanica(sup_o2) or bool(VENTILACAO_NAO_INVASIVA.search(sup_o2 or ""))


# ── série ────────────────────────────────────────────────────────────────────


def _resumir_serie(nome: NomeDoVital, serie: Serie) -> ResumoDoVital:
    celulas = celulas_da_serie(serie)
    legiveis = [(valor, celula) for celula in celulas if (valor := _valor(celula)) is not None]
    avisos = _aviso_de_ilegiveis(nome, serie, len(celulas) - len(legiveis))
    if not legiveis:
        return ResumoDoVital(nome, avisos=avisos)
    decrescente = [_escrever(nome, celula) for _, celula in sorted(legiveis, key=lambda leitura: -leitura[0])]
    contagens = [(sum(limiar.ultrapassado_por(valor) for valor, _ in legiveis), limiar) for limiar in LIMIARES[nome]]
    return ResumoDoVital(
        nome,
        maximo=decrescente[0],
        minimo=_escrever(nome, min(legiveis, key=lambda leitura: leitura[0])[1]),
        flags=_escrever_flags((vezes, limiar.rotulo) for vezes, limiar in contagens),
        avisos=avisos,
        glicemias=decrescente if nome == "Dx" else [],
    )


def _aviso_de_ilegiveis(nome: NomeDoVital, serie: Serie, quantas: int) -> list[str]:
    if not quantas:
        return []
    horas = [
        f"{hora_da_folha(chave):02d} h"
        for chave, leitura in (serie.items() if isinstance(serie, dict) else ())
        if any(_valor(celula) is None for celula in (leitura if isinstance(leitura, list) else [leitura]))
    ]
    onde = f" ({', '.join(horas)})" if horas else ""
    return [f"{nome}: {quantas} aferição(ões) ilegível(is) fora do Máx - Mín{onde}"]


# ── agregado (só máximo e mínimo) ────────────────────────────────────────────


def _resumir_agregado(nome: NomeDoVital, agregado: AgregadoDoVital) -> ResumoDoVital:
    maximo, minimo = _valor(agregado.max), _valor(agregado.min)
    ilegivel = any(
        celula is not None and valor is None for celula, valor in ((agregado.max, maximo), (agregado.min, minimo))
    )
    cruzados = [
        limiar.rotulo for limiar in LIMIARES[nome] if limiar.ultrapassado_por(minimo if limiar.sinal == "<" else maximo)
    ]
    flags, avisos = _flags_do_agregado(nome, agregado.flag, cruzados, completo=None not in (maximo, minimo))
    sem_contagem = [rotulo for rotulo in cruzados if not any(rotulo in flag for flag in flags)]
    return ResumoDoVital(
        nome,
        maximo=_escrever(nome, agregado.max),
        minimo=_escrever(nome, agregado.min),
        flags=flags,
        avisos=([f"{nome}: máximo ou mínimo ilegível no agregado"] if ilegivel else [])
        + avisos
        + [
            f"{nome}: o agregado passa do limiar {rotulo} sem a contagem: conferir quantas vezes"
            for rotulo in sem_contagem
        ],
    )


def _flags_do_agregado(
    nome: NomeDoVital, vezes: int | dict[str, int] | None, cruzados: list[str], *, completo: bool
) -> tuple[list[str], list[str]]:
    """(flags, avisos). Contagem sem limiar só vira flag se der para saber a qual limiar ela se refere."""
    if isinstance(vezes, dict):
        return _escrever_flags((n, rotulo) for rotulo, n in vezes.items()), []
    if not vezes:
        return [], []
    rotulos = [limiar.rotulo for limiar in LIMIARES[nome]]
    possiveis = cruzados if len(cruzados) == 1 else rotulos
    flags, avisos = [], []
    if len(possiveis) == 1:
        flags = _escrever_flags([(vezes, possiveis[0])])
    else:
        avisos.append(f"{nome}: flag {vezes}x sem saber o limiar ({' ou '.join(rotulos)}): fora do bloco, conferir")
    if not cruzados and completo:
        avisos.append(f"{nome}: flag {vezes}x, mas o máx/mín não passa do limiar: conferir")
    return flags, avisos


# ── célula ───────────────────────────────────────────────────────────────────


def _escrever_flags(contagens: Iterable[tuple[int, str]]) -> list[str]:
    return [f"[{vezes}x {rotulo}]" for vezes, rotulo in contagens if vezes]


def _valor(celula: Celula | None) -> float | None:
    numero = ler_numero(celula)
    return None if numero is None else float(numero)


def _escrever(nome: NomeDoVital, celula: Celula | None) -> str:
    """TAX com uma casa, os outros inteiros; "< 20" sai como na folha, não como o 19,9 da conta."""
    if isinstance(celula, str) and (limite := ABAIXO_OU_ACIMA.fullmatch(celula.strip().replace(" ", ""))):
        return f"{limite[1]} {escrever_medida(float(limite[2].replace(',', '.')))}"
    casas = 1 if nome == "TAX" else 0
    return escrever_numero(_valor(celula), casas_minimas=casas, casas_maximas=casas, meio_para_cima=False)
