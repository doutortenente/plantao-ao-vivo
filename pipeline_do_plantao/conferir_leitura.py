"""Valida os JSON de `<plantao>/leitura/` com os modelos Pydantic e lista cada erro com arquivo, linha e campo.

As mensagens do Pydantic saem em português pelo pydantic-i18n, com as frases de `modelos_texto/erros_da_leitura/`.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, TypeAdapter, ValidationError
from pydantic_i18n import JsonLoader, PydanticI18n

from pipeline_do_plantao.escolher_banco import RAIZ_DO_REPOSITORIO
from pipeline_do_plantao.modelos_da_leitura import (
    ARQUIVOS_DA_LEITURA,
    ARQUIVOS_DA_SEGUNDA_LEITURA,
    PASTA_DA_SEGUNDA_LEITURA,
    PREFIXO_DA_SEGUNDA_LEITURA,
    QUANTAS_LINHAS,
)

OUTROS_ARQUIVOS_DA_PASTA = ("diferencas_aceitas",)
IDIOMA = "pt_BR"
TRADUTOR = PydanticI18n(JsonLoader(str(RAIZ_DO_REPOSITORIO / "modelos_texto" / "erros_da_leitura")), default_locale=IDIOMA)


class LeituraComErros(ValueError):
    pass


@dataclass
class LeituraConferida:
    linhas: dict[str, list[BaseModel]] = field(default_factory=dict)
    erros: list[str] = field(default_factory=list)
    chave_plantao: str = ""


def ler_pasta(pasta: Path) -> LeituraConferida:
    """Junta `nome.json` e `nome.<parte>.json` de `<pasta>/leitura/` e da `segunda-leitura/` que há dentro dela."""
    formulario = ARQUIVOS_DA_LEITURA | ARQUIVOS_DA_SEGUNDA_LEITURA
    leitura = LeituraConferida(linhas={nome: [] for nome in formulario})
    da_segunda = f"{PASTA_DA_SEGUNDA_LEITURA}/"
    recusados = set()
    for arquivo in (*sorted((pasta / "leitura").glob("*.json")), *sorted((pasta / "leitura").glob(f"{da_segunda}*.json"))):
        onde = da_segunda if arquivo.parent.name == PASTA_DA_SEGUNDA_LEITURA else ""
        nome = (PREFIXO_DA_SEGUNDA_LEITURA if onde else "") + arquivo.name.split(".")[0]
        if nome in OUTROS_ARQUIVOS_DA_PASTA:
            continue
        if nome not in formulario:
            leitura.erros.append(f"{onde}{arquivo.stem}: não é arquivo do formulário")
            continue
        try:
            leitura.linhas[nome] += TypeAdapter(list[formulario[nome]]).validate_json(arquivo.read_bytes())
        except ValidationError as recusa:
            recusados.add(nome)
            leitura.erros += _descrever(onde + arquivo.stem, recusa)
    for nome, quantas in QUANTAS_LINHAS.items():
        if nome in recusados:
            continue
        try:  # só depois de juntar as partes se sabe quantas linhas são
            TypeAdapter(Annotated[list[ARQUIVOS_DA_LEITURA[nome]], quantas]).validate_python(leitura.linhas[nome])
        except ValidationError as recusa:
            leitura.erros += _descrever(nome, recusa)
    if leitura.linhas["plantao"]:
        leitura.chave_plantao = leitura.linhas["plantao"][0].chave
    return leitura


def _descrever(arquivo: str, recusa: ValidationError) -> list[str]:
    """`pacientes.02, linha 1, sexo: tem de ser 'M' ou 'F'`; linha e item contam a partir de 1."""
    return [
        ", ".join([arquivo, *(f"linha {numero + 1}" for numero in erro["loc"][:1]),
                   *(f"item {parte + 1}" if isinstance(parte, int) else parte for parte in erro["loc"][1:])])
        + f": {erro['msg']}"
        for erro in TRADUTOR.translate(recusa.errors(), locale=IDIOMA)]
