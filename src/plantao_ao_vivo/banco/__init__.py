"""O banco do plantão: um arquivo DuckDB com cada plantão guardado, leito a leito, e os exames por coleta.

  carga.py     guarda um plantão (comando `guardar`). Guardar de novo troca tudo daquele plantão, numa transação só.
  consulta.py  lê: o último plantão guardado, a evolução anterior de cada leito, os exames de um paciente; e roda
               uma consulta SQL de leitura (`uv run python -m plantao_ao_vivo.banco.consulta "SELECT ..."`).

Três tabelas, todas com a coluna `plantao` (a chave "UTI 2|2026-01-01|diurno"):

  plantoes  uma linha por plantão: unidade, data, turno, ordem (para achar o anterior), pasta, quando foi guardado
  leitos    uma linha por leito do plantão: nome, paciente (o nome sem acento, em maiúsculas), texto (a evolução que
            o motor escreveu) e dados (o leito inteiro do JSON do plantão)
  exames    uma linha por valor de exame: leito, paciente, coleta (hora de Brasília), fonte, sigla e valor como veio

Onde fica o arquivo, nesta ordem: o parâmetro `banco` do comando, a variável PLANTAO_BANCO, e por fim
`banco/plantao.duckdb` dentro da pasta dos plantões (PLANTAO_LOCAL, a mesma do plantao_sync.py).

O banco é cópia, não a fonte: tudo o que está nele sai do `plantao.json` e do material de cada pasta de plantão,
e rodar o `guardar` de novo em cada pasta refaz o arquivo inteiro.
"""
import os
import re
import unicodedata
from pathlib import Path

PASTA_DOS_PLANTOES = Path.home() / "Downloads" / "DOCS-E-RASCUNHOS-PLANTOES"  # o padrão do plantao_sync.py
ARQUIVO = Path("banco") / "plantao.duckdb"


class Erro(Exception):
    """O banco não pôde ser lido ou escrito. A mensagem é a frase que vai para a tela."""


def caminho(banco=None):
    """O arquivo do banco: o que foi dito, o da variável PLANTAO_BANCO ou o padrão, dentro da pasta dos plantões."""
    if banco:
        return Path(str(banco)).expanduser()
    if os.environ.get("PLANTAO_BANCO"):
        return Path(os.environ["PLANTAO_BANCO"]).expanduser()
    return Path(os.environ.get("PLANTAO_LOCAL") or PASTA_DOS_PLANTOES).expanduser() / ARQUIVO


def paciente(nome):
    """O nome como chave: sem acento, em maiúsculas, só letras e números, um espaço entre as palavras."""
    s = unicodedata.normalize("NFD", str(nome or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").upper()
    return " ".join(re.sub(r"[^A-Z0-9]+", " ", s).split())


def unidade(nome):
    """A unidade como chave: "UTI 2", "uti2" e "Uti  2" são a mesma ("UTI2")."""
    return paciente(nome).replace(" ", "")


def rotulo(pasta):
    """O nome da pasta do plantão: a pasta de trabalho fica dentro dela (<plantão>/trabalho)."""
    pasta = Path(str(pasta)).expanduser().resolve()
    return pasta.parent.name if pasta.name == "trabalho" else pasta.name


def leito(numero):
    """O número do leito como o resto do código escreve: texto, com dois dígitos ("7" vira "07")."""
    return str(numero if numero is not None else "").strip().zfill(2)
