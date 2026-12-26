"""Dias de ATB (início = D0) e de UTI (admissão = D1), contados pela data do plantão.

- contar_dias_de_atb(texto, data_do_plantao): escreve o D de cada "(I: dd/mm)"; devolve ContagemDeAtb, com o texto, os
  avisos e `dias_por_droga` (genérico -> D), que serve para conferir_dias_soltos.
- conferir_dias_soltos(texto, onde, dias_por_droga): avisos dos "(Dn)" sem data de início que não batem e dos "D?".
- dia_de_uti(dia_uti, admissao_uti, data_do_plantao): (dia_uti corrigido, avisos). O que não dá para contar fica como
  estava.

Nenhum aviso traz o leito: quem percorre o plantão põe o "Lxx: " na frente.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

from plantao.clinica.alertas_da_prescricao import droga_antes, suspenso
from plantao.numeros_e_datas import ler_data

ATB_COM_INICIO = re.compile(r"\((?:D(\?|\d+),\s*)?I:\s*(\d{1,2}/\d{1,2}(/\d{2,4})?)\)")
D_SEM_INICIO = re.compile(r"\(D(\?|\d+)\)")
SEPARADOR_DE_ORACAO = re.compile(r";|[,.]\s")
DATA_COM_ANO = re.compile(r"\s*\d{1,2}/\d{1,2}/\d{2,4}")
DIA_DE_UTI = re.compile(r"\bD\s*(\d+)\s*UTI\b", re.I)
SO_O_DIA = re.compile(r"\s*D\s*(\d+)\s*")

MAXIMO_DE_DIAS_DE_ATB = 60
MAXIMO_DE_DIAS_DE_UTI = 365
MAXIMO_DE_DIAS_DE_UTI_SEM_ANO = 180


@dataclass
class ContagemDeAtb:
    texto: str
    avisos: list[str] = field(default_factory=list)
    dias_por_droga: dict[str, int] = field(default_factory=dict)


# ── ATB ──────────────────────────────────────────────────────────────────────


def contar_dias_de_atb(texto: str, data_do_plantao: date | None) -> ContagemDeAtb:
    """O D de um ATB suspenso na mesma oração não é recontado: fica o dia em que ele parou."""
    contagem = ContagemDeAtb(texto)
    if data_do_plantao is None:
        return contagem

    def recontar(achado: re.Match[str]) -> str:
        if _suspenso_na_oracao(texto, achado):
            return achado[0]
        dias = _dias_desde_o_inicio(achado, data_do_plantao, contagem.avisos)
        if dias is None:
            return achado[0]
        if droga := droga_antes(texto, achado.start()):
            contagem.dias_por_droga[droga] = dias
        return f"(D{dias}, I: {achado[2]})"

    contagem.texto = ATB_COM_INICIO.sub(recontar, texto)
    return contagem


def conferir_dias_soltos(texto: str, onde: str, dias_por_droga: Mapping[str, int]) -> list[str]:
    avisos = []
    for achado in D_SEM_INICIO.finditer(texto):
        if achado[1] == "?":
            avisos.append(f'"D?" sem data de início em `{onde}`: {texto[:70]}')
            continue
        droga = droga_antes(texto, achado.start())
        contado = dias_por_droga.get(droga) if droga else None
        if contado is not None and int(achado[1]) != contado:
            trecho = texto[max(0, achado.start() - 30) : achado.end()].lstrip(" -;,")
            avisos.append(f'`{onde}` tem "…{trecho}", mas a conta dá D{contado} para {droga}: conferir')
    if "(D?," in texto and not suspenso(texto):
        avisos.append(f'"D?" não calculado em `{onde}`: {texto[:70]}')
    return avisos


def _suspenso_na_oracao(texto: str, achado: re.Match[str]) -> bool:
    antes = SEPARADOR_DE_ORACAO.split(texto[: achado.start()])[-1]
    depois = SEPARADOR_DE_ORACAO.split(texto[achado.end() :])[0]
    return suspenso(antes) or suspenso(depois)


def _dias_desde_o_inicio(achado: re.Match[str], data_do_plantao: date, avisos: list[str]) -> int | None:
    """Dias desde o início; None quando a data não serve (o motivo vai para `avisos`)."""
    escrito, inicio_escrito, ano = achado.groups()
    inicio = ler_data(inicio_escrito, data_do_plantao)
    if inicio is None or inicio > data_do_plantao:
        avisos.append(f"ATB com início inválido ou depois do plantão: {achado[0]}")
        return None
    dias = (data_do_plantao - inicio).days
    if dias > MAXIMO_DE_DIAS_DE_ATB and not ano:
        avisos.append(f"ATB com início {inicio_escrito} daria D{dias} ({achado[0]}): conferir a data de início")
        return None
    if dias > MAXIMO_DE_DIAS_DE_ATB:
        avisos.append(f"ATB há {dias} dias ({achado[0]}): conferir a data de início")
    if escrito not in (None, "?") and int(escrito) != dias:
        dia_e_mes = inicio_escrito.removesuffix(ano or "")
        avisos.append(f"ATB: estava D{escrito}, a conta dá D{dias} (início {dia_e_mes} = D0) — corrigido")
    return dias


# ── UTI ──────────────────────────────────────────────────────────────────────


def dia_de_uti(
    dia_uti: str | None, admissao_uti: str | None, data_do_plantao: date | None
) -> tuple[str | None, list[str]]:
    if not admissao_uti or data_do_plantao is None:
        return dia_uti, []
    admissao = ler_data(admissao_uti, data_do_plantao)
    if admissao is None:
        return dia_uti, [f"admissao_uti ilegível ({admissao_uti}): dia de UTI não calculado"]
    dia = (data_do_plantao - admissao).days + 1
    maximo = MAXIMO_DE_DIAS_DE_UTI if DATA_COM_ANO.match(admissao_uti) else MAXIMO_DE_DIAS_DE_UTI_SEM_ANO
    if admissao > data_do_plantao or dia > maximo:
        return dia_uti, [
            f"admissao_uti {admissao_uti} implausível para o plantão (daria D{dia}): dia de UTI não mexido, conferir"
        ]
    if not dia_uti or not dia_uti.strip():
        return f"D{dia} UTI", []
    escrito = DIA_DE_UTI.search(dia_uti) or SO_O_DIA.fullmatch(dia_uti)
    if escrito is None:
        return dia_uti, [f'dia_uti fora do formato "Dn UTI" ("{dia_uti}"): a conta dá D{dia} UTI — conferir']
    avisos = []
    if int(escrito[1]) != dia:
        avisos.append(f"dia de UTI estava D{escrito[1]}, a conta dá D{dia} (admissão = D1) — corrigido")
    novo = f"D{dia} UTI" if escrito.re is DIA_DE_UTI else f"D{dia}"
    return dia_uti[: escrito.start()] + novo + dia_uti[escrito.end() :], avisos
