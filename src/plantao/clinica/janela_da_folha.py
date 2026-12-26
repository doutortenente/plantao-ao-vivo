"""Janela que a folha cobre de verdade; o título nunca diz 24 h sem ter as 24 h.

- janela_efetiva(leito, meta): (janela dos vitais, avisos). "24 h" com a folha completa, senão a real ("07 - 19 h");
  ALERTA quando falta o começo do diurno; o recorte pedido sai como foi escrito.
- janela_do_balanco(leito, meta, janela_dos_vitais): o mesmo pelas células do balanço (a das 18 h vai até as 19 h).
- cobertura(leito): Cobertura com o Trecho dos vitais e o do balanço (None sem série por hora); `balanco.duracao` são
  as horas do débito urinário.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from plantao.clinica.celulas_da_folha import horas_da_serie
from plantao.contrato_do_plantao import Leito, Meta
from plantao.numeros_e_datas import ORDEM_DAS_HORAS_DA_FOLHA

DIA_INTEIRO = "24 h"
HORARIOS_DA_FOLHA = (7, 9, 11, 13, 15, 17, 19, 21, 23, 1, 3, 5)  # aferição de 2 em 2 h (Mod. 0120-01)
POSICAO_DAS_19_H = 12


@dataclass(frozen=True)
class Trecho:
    """Começo e fim em horas depois das 07 h: 0 = 07 h, 12 = 19 h, 22 = 05 h."""

    inicio: int
    fim: int

    @property
    def duracao(self) -> int:
        return self.fim - self.inicio

    @property
    def dia_inteiro(self) -> bool:
        """Começa até as 08 h (folha de hora par) e chega às 05 h."""
        return self.inicio <= 1 and self.fim >= 22

    @property
    def texto(self) -> str:
        return f"{_hora(self.inicio)} - {_hora(self.fim)} h"


@dataclass(frozen=True)
class Cobertura:
    vitais: Trecho | None
    balanco: Trecho | None


def cobertura(leito: Leito) -> Cobertura:
    aferidas = _posicoes(leito.vitais.values())
    somadas = _posicoes(item.serie for item in leito.ganhos + leito.perdas)
    return Cobertura(
        vitais=Trecho(min(aferidas), max(aferidas)) if aferidas else None,
        balanco=Trecho(min(somadas), max(somadas) + 1) if somadas else None,  # a célula das 18 h vai até as 19 h
    )


def janela_efetiva(leito: Leito, meta: Meta) -> tuple[str, list[str]]:
    pedida = leito.janela or meta.janela or DIA_INTEIRO
    if re.fullmatch(r"24\s*h(oras)?", pedida.strip(), re.I):
        pedida = DIA_INTEIRO
    if pedida != DIA_INTEIRO or leito.recorte or meta.recorte:
        return pedida, []
    trecho = cobertura(leito).vitais
    if trecho is None:
        sem_hora = any(isinstance(vital, list) for vital in leito.vitais.values())
        return pedida, (["séries sem hora: o motor não conferiu se a janela de 24 h está completa"] if sem_hora else [])
    if trecho.dia_inteiro:
        return DIA_INTEIRO, _aviso_de_horario_faltando(leito)
    return trecho.texto, [_aviso_de_janela_parcial(trecho)]


def janela_do_balanco(leito: Leito, meta: Meta, janela_dos_vitais: str) -> str:
    recorte_pedido = leito.recorte or meta.recorte or not re.fullmatch(r"24 h|\d{2} - \d{2} h", janela_dos_vitais)
    trecho = cobertura(leito).balanco
    if recorte_pedido or trecho is None:
        return janela_dos_vitais
    return DIA_INTEIRO if trecho.dia_inteiro else trecho.texto


def _aviso_de_janela_parcial(trecho: Trecho) -> str:
    inicio, fim = _hora(trecho.inicio), _hora(trecho.fim)
    if trecho.inicio > 1:
        falta = "faltou o diurno" if trecho.inicio >= POSICAO_DAS_19_H else "faltou o começo do diurno"
        return (
            f"ALERTA: janela pedida é 24 h, mas só há dados de {inicio} a {fim} h ({falta}): "
            f"o título saiu {trecho.texto}"
        )
    falta = "faltou o noturno" if trecho.fim <= POSICAO_DAS_19_H else "faltou o fim do noturno"
    return f"janela real {trecho.texto}: a folha não tem dados depois das {fim} h ({falta})"


def _aviso_de_horario_faltando(leito: Leito) -> list[str]:
    """Buraco no meio da folha, pela PAS, PAM e FC (ou por todos, sem elas). Folha de hora par não é conferida."""
    principais = _horas(leito.vitais.get(nome) for nome in ("PAS", "PAM", "FC"))
    aferidas = principais or _horas(leito.vitais.values())
    faltam = [hora for hora in HORARIOS_DA_FOLHA if hora not in aferidas]
    if not faltam or len(faltam) == len(HORARIOS_DA_FOLHA):
        return []
    return ["janela 24 h com aferição faltando às " + ", ".join(f"{hora:02d} h" for hora in faltam)]


def _horas(series: Iterable[object]) -> set[int]:
    return {hora for serie in series for hora in horas_da_serie(serie)}


def _posicoes(series: Iterable[object]) -> set[int]:
    return {ORDEM_DAS_HORAS_DA_FOLHA.index(hora) for hora in _horas(series)}


def _hora(posicao: int) -> str:
    return f"{(posicao + 7) % 24:02d}"
