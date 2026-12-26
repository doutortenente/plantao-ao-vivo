"""Leito e meta com só o obrigatório do contrato; cada teste acrescenta os campos que provam a regra."""

from typing import Any

from plantao.contrato_do_plantao import Leito, Meta

FICHA = {"infusoes": [], "sistemas": [], "vigiar": [], "lab": []}


def leito_minimo(**campos: Any) -> Leito:
    dados = {
        "leito": "99", "nome": "Paciente", "idade_sexo": "60M", "dia_uti": "D2 UTI", "hd": "PNM",
        "alergia": "nega", "dispositivos": "CVC", "ficha": FICHA,
    }  # fmt: skip
    return Leito.model_validate(dados | campos)


def meta_minima(**campos: Any) -> Meta:
    dados = {"unidade": "UTI 2", "data": "01/01/2026", "turno": "noturno", "data_prescricao": "01/01"}
    return Meta.model_validate(dados | campos)


def plantao_minimo_com_ficha(meta: dict[str, Any] | None = None, **campos_do_leito: Any) -> dict[str, Any]:
    """O JSON de um plantão de um leito, como chega do arquivo: passa na validação e cabe em 1 folha."""
    leito = leito_minimo(**campos_do_leito).model_dump(mode="json", exclude_unset=True)
    return {"meta": meta_minima(**(meta or {})).model_dump(mode="json", exclude_unset=True), "leitos": [leito]}
