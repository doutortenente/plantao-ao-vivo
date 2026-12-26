"""Valida os JSON de `<plantao>/leitura/` com os modelos Pydantic e lista cada erro com arquivo, linha e campo."""
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, TypeAdapter, ValidationError

from pipeline_do_plantao.modelos_da_leitura import ARQUIVOS_DA_LEITURA

ARQUIVOS_OBRIGATORIOS = ("plantao", "pacientes", "sinais_vitais")
OUTROS_ARQUIVOS_DA_PASTA = ("diferencas_aceitas",)


class LeituraComErros(ValueError):
    pass


@dataclass
class LeituraConferida:
    linhas: dict[str, list[BaseModel]] = field(default_factory=dict)
    erros: list[str] = field(default_factory=list)
    chave_plantao: str = ""


def ler_pasta(pasta: Path) -> LeituraConferida:
    """Junta `nome.json` e `nome.<parte>.json` de `<pasta>/leitura/`."""
    leitura = LeituraConferida(linhas={nome: [] for nome in ARQUIVOS_DA_LEITURA})
    recusados = set()
    for arquivo in sorted((pasta / "leitura").glob("*.json")):
        nome = arquivo.name.split(".")[0]
        if nome in OUTROS_ARQUIVOS_DA_PASTA:
            continue
        if nome not in ARQUIVOS_DA_LEITURA:
            leitura.erros.append(f"{arquivo.stem}: não é arquivo do formulário")
            continue
        try:
            leitura.linhas[nome] += TypeAdapter(list[ARQUIVOS_DA_LEITURA[nome]]).validate_json(arquivo.read_bytes())
        except ValidationError as recusa:
            recusados.add(nome)
            leitura.erros += [_descrever(arquivo.stem, erro["loc"], erro["msg"]) for erro in recusa.errors()]
    leitura.erros += [f"{nome}: arquivo obrigatório sem linhas" for nome in ARQUIVOS_OBRIGATORIOS
                      if not leitura.linhas[nome] and nome not in recusados]
    if len(leitura.linhas["plantao"]) > 1:
        leitura.erros.append("plantao: tem de ter uma linha só")
    if leitura.linhas["plantao"]:
        leitura.chave_plantao = leitura.linhas["plantao"][0].chave
    return leitura


def _descrever(arquivo: str, lugar: tuple[int | str, ...], mensagem: str) -> str:
    indice = "".join(f"[{parte}]" for parte in lugar[:1])
    campo = "".join(f".{parte}" for parte in lugar[1:])
    return f"{arquivo}{indice}{campo}: {mensagem}"
