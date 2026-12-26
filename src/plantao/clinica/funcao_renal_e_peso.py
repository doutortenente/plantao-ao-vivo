"""O que depende do peso e da altura: peso predito, VC alvo, Cockcroft-Gault, débito urinário e KDIGO.

- medidas(leito): Medidas(peso_kg, altura_cm), cada uma None se faltar ou for ilegível.
- idade_e_sexo("90F"): (90, "F"); fora do formato, (None, None).
- peso_predito(sexo, altura_cm), volume_corrente_alvo(peso_predito), imc(peso_kg, altura_cm): as contas.
- clearance_de_creatinina(idade, sexo, peso_kg, creatinina): Cockcroft-Gault em ml/min, com o peso real.
- creatinina(linhas do laboratório): (atual, anterior) da linha "CR: 1,4 => 1,5 mg/dl".
- em_terapia_renal_substitutiva(leito): True com UF ou diálise nas perdas, ou linha TRS na ficha; aí ClCr e KDIGO pelo
  débito não valem.
- debito_urinario(diurese_ml, leito, meta, janela_dos_vitais): (DebitoUrinario ou None, avisos).
- estagio_kdigo_pelo_debito(ml_kg_h, horas): 1, 2, 3 ou None.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from plantao.clinica.balanco_hidrico import DIURESE
from plantao.clinica.celulas_da_folha import (
    arredondar,
    celulas_da_serie,
    escrever_medida,
    ler_medida,
    ler_ml,
)
from plantao.clinica.janela_da_folha import DIA_INTEIRO, cobertura, janela_do_balanco
from plantao.contrato_do_plantao import ItemDeBalanco, Leito, Meta
from plantao.numeros_e_datas import escrever_numero
from plantao.texto_sem_acento import sem_acento

IDADE_E_SEXO = re.compile(r"\s*(\d{1,3})\s*([MF])\b", re.I)
LINHA_DA_CREATININA = re.compile(r"\s*CR\s*:\s*(.+?)\s*mg/dl", re.I)
SETA_DA_SERIE = re.compile(r"[-=]>")  # "->" vem das evoluções antigas
PERDA_POR_TRS = re.compile(r"\buf\b|cvvh|dialis|hemodi")


# ── peso e altura ────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Medidas:
    peso_kg: float | None
    altura_cm: float | None


def medidas(leito: Leito) -> Medidas:
    peso = leito.peso_kg
    return Medidas(peso_kg=None if isinstance(peso, str) else peso, altura_cm=leito.altura_cm)


def idade_e_sexo(texto: str) -> tuple[int, str] | tuple[None, None]:
    lido = IDADE_E_SEXO.match(texto)
    return (int(lido[1]), lido[2].upper()) if lido else (None, None)


def peso_predito(sexo: str, altura_cm: float) -> float:
    """ARDSNet, em kg."""
    return (50 if sexo == "M" else 45.5) + 0.91 * (altura_cm - 152.4)


def volume_corrente_alvo(peso_predito_kg: float) -> tuple[int, int]:
    """6 a 8 ml/kg de peso predito, em ml."""
    return round(6 * peso_predito_kg), round(8 * peso_predito_kg)


def imc(peso_kg: float, altura_cm: float) -> float:
    return peso_kg / (altura_cm / 100) ** 2


# ── creatinina ───────────────────────────────────────────────────────────────


def clearance_de_creatinina(idade: int, sexo: str, peso_kg: float, creatinina_mg_dl: float) -> float:
    return (140 - idade) * peso_kg / (72 * creatinina_mg_dl) * (0.85 if sexo == "F" else 1)


def creatinina(linhas: Iterable[str]) -> tuple[float | None, float | None]:
    """Com a atual ilegível, (None, None): a da véspera não vale como atual."""
    for linha in linhas:
        for parte in linha.split("|"):
            if achada := LINHA_DA_CREATININA.match(parte):
                serie = [ler_medida(valor) for valor in SETA_DA_SERIE.split(achada[1])]
                anterior = serie[-2] if len(serie) > 1 else None
                return (None, None) if serie[-1] is None else (serie[-1], anterior)
    return None, None


# ── débito urinário ──────────────────────────────────────────────────────────


@dataclass(frozen=True)
class DebitoUrinario:
    ml_kg_h: float
    horas: float
    kdigo: int | None  # em TRS, sempre None

    @property
    def texto(self) -> str:
        ml_kg_h = escrever_numero(self.ml_kg_h, casas_minimas=2, milhar=False)
        return f"{ml_kg_h} ml/kg/h em {escrever_medida(self.horas)} h"

    @property
    def linha(self) -> str:
        return f"Débito urinário: {self.texto}" + (f" [KDIGO {self.kdigo} pelo débito]" if self.kdigo else "")


def debito_urinario(
    diurese_ml: float, leito: Leito, meta: Meta, janela_dos_vitais: str
) -> tuple[DebitoUrinario | None, list[str]]:
    """Débito com o estágio tirado do número mostrado (2 casas), para não sair "0,50 [KDIGO 2]"."""
    peso_kg = medidas(leito).peso_kg
    if peso_kg is None:
        return None, []
    horas = _horas_do_balanco(leito, meta, janela_dos_vitais)
    if horas is None:
        return None, [
            f'débito urinário em ml/kg/h não calculado: janela "{janela_dos_vitais}" sem `horas_balanco` '
            "(quantas horas o balanço cobre)"
        ]
    if any(DIURESE.search(perda.nome) and _tem_celula_ilegivel(perda) for perda in leito.perdas):
        return None, [
            "débito urinário em ml/kg/h não calculado: diurese com célula ilegível (a soma sairia subestimada)"
        ]
    if diurese_ml <= 0:
        return None, [
            "diurese 0 ml: confirmar se é anúria (SVD) ou diurese não quantificada (fralda); "
            "KDIGO pelo débito não calculado"
        ]
    ml_kg_h = arredondar(diurese_ml / horas / peso_kg, 2)
    kdigo = None if em_terapia_renal_substitutiva(leito) else estagio_kdigo_pelo_debito(ml_kg_h, horas)
    return DebitoUrinario(ml_kg_h, horas, kdigo), []


def estagio_kdigo_pelo_debito(ml_kg_h: float, horas: float) -> int | None:
    if horas >= 24 and ml_kg_h < 0.3:
        return 3
    if horas >= 12 and ml_kg_h < 0.5:
        return 2
    if horas >= 6 and ml_kg_h < 0.5:
        return 1
    return None


def em_terapia_renal_substitutiva(leito: Leito) -> bool:
    pela_perda = any(PERDA_POR_TRS.search(sem_acento(perda.nome)) for perda in leito.perdas)
    return pela_perda or any(rotulo.strip().upper() == "TRS" for rotulo, _ in leito.ficha.infusoes)


def _horas_do_balanco(leito: Leito, meta: Meta, janela_dos_vitais: str) -> float | None:
    """As horas declaradas; sem elas, as da folha: 24 ou as que as células do balanço cobrem."""
    declaradas = meta.horas_balanco if leito.horas_balanco is None else leito.horas_balanco
    if declaradas is not None:
        return declaradas
    if janela_do_balanco(leito, meta, janela_dos_vitais) == DIA_INTEIRO:
        return 24
    trecho = cobertura(leito).balanco
    return trecho.duracao if trecho else None


def _tem_celula_ilegivel(item: ItemDeBalanco) -> bool:
    celulas = [item.ml] if item.serie is None else celulas_da_serie(item.serie)
    return any(ler_ml(celula) is None for celula in celulas)
