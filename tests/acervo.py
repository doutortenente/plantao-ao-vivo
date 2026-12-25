# -*- coding: utf-8 -*-
"""
acervo.py — a única porta dos testes para o dado real: as evoluções e admissões da pasta em PLANTAO_REAL (a pasta de um
plantão ou a pasta com vários). A leitura é uma só por rodada; cada função devolve cópia do texto.

  @acervo.com_acervo                    na classe ou no teste: sem a variável, pula com "sem PLANTAO_REAL"
  documentos() -> [Documento]           todo .docx e .txt da pasta, com o que `conferir_real.documentos` diz de cada um
  arquivos() -> [str]                   os que têm leito de evolução ou admissão, pelo caminho a partir da pasta
  leitos(documento=None, exigidos=False) -> [Leito]
                                        os leitos conferidos; `documento` é "evolução" ou "admissão", e `exigidos` deixa
                                        só os de 20/12/2026 em diante. `leito.lido` é o que o leitor devolveu
  pares() -> [Par]                      a evolução de um dia e a do dia seguinte: mesmo leito, mesmo nome
  linhas(arquivo) -> [str]              as linhas de um documento
  registro(leito, tirar=None, trocar=None) -> [str]
                                        as linhas do leito, do cabeçalho até o próximo leito, com uma alteração
  alterar(linhas, tirar=None, trocar=None) -> [str]
                                        cópia das linhas com uma alteração. `tirar`: expressão da linha que sai.
                                        `trocar`: (expressão, novo), na forma do `re.sub`; o "\\n" do novo quebra a
                                        linha. Vale a primeira linha que casa; nenhuma linha casa = LookupError
  com_a_forma(*expressoes, **filtro) -> Leito
                                        o primeiro leito (filtros de `leitos`) que tem, para cada expressão, uma linha
                                        que casa
  dois(*expressoes, **filtro) -> (Leito, Leito)
                                        dois leitos assim, de número e nome diferentes
  gravar(linhas, pasta, nome="evolucoes.txt") -> Path
                                        escreve as linhas num .txt de uma pasta temporária, para rodar os comandos

Caso que a pasta não tem (`leitos`, `com_a_forma`, `dois`) pula o teste com "sem caso na pasta: ...": a pasta pode ser
a de um plantão só. Peça em `com_a_forma` todas as linhas que o teste altera.
O caso de erro é um registro real com uma alteração. A mensagem do teste cita arquivo, leito e número da linha.
"""
import os
import re
import sys
import unicodedata
import unittest
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gerador"))
import conferir_real  # noqa: E402
import evolucao_anterior  # noqa: E402

PASTA = Path(os.environ["PLANTAO_REAL"]) if os.environ.get("PLANTAO_REAL") else None
com_acervo = unittest.skipUnless(PASTA, "sem PLANTAO_REAL")


@lru_cache(maxsize=None)
def _documentos():
    return tuple(conferir_real.documentos(PASTA))


@lru_cache(maxsize=None)
def _pares():
    return tuple(conferir_real.pares(leitos()))


@lru_cache(maxsize=None)
def _linhas(arquivo):
    return tuple(unicodedata.normalize("NFC", x) for x in evolucao_anterior.linhas_do_arquivo(PASTA / arquivo))


def documentos():
    return list(_documentos())


def arquivos():
    return [d.arquivo for d in documentos() if d.leitos]


def leitos(documento=None, exigidos=False):
    achados = [r for d in documentos() for r in d.leitos
               if documento in (None, r.documento) and (r.exigido or not exigidos)]
    if not achados:
        raise unittest.SkipTest(f"sem caso na pasta: leito de {documento or 'evolução ou admissão'}"
                                + (" de 20/12/2026 em diante" if exigidos else ""))
    return achados


def pares():
    return list(_pares())


def linhas(arquivo):
    return list(_linhas(arquivo))


def alterar(linhas, tirar=None, trocar=None):
    padrao, novo = (tirar, None) if tirar else trocar
    for i, linha in enumerate(linhas):
        if re.search(padrao, linha):
            troca = [] if tirar else re.sub(padrao, novo, linha, count=1).split("\n")
            return [*linhas[:i], *troca, *linhas[i + 1:]]
    raise LookupError(f"nenhuma linha casa com {padrao!r}")


def registro(leito, tirar=None, trocar=None):
    inicio, fim = leito.trecho
    do_leito = linhas(leito.arquivo)[inicio:fim]
    return alterar(do_leito, tirar, trocar) if tirar or trocar else do_leito


def _com_as_formas(expressoes, filtro):
    return [leito for leito in leitos(**filtro)
            if all(any(re.search(e, x) for x in registro(leito)) for e in expressoes)]


def com_a_forma(*expressoes, **filtro):
    for leito in _com_as_formas(expressoes, filtro):
        return leito
    raise unittest.SkipTest("sem caso na pasta: leito com " + ", ".join(map(repr, expressoes)))


def dois(*expressoes, **filtro):
    um, *outros = _com_as_formas(expressoes, filtro) or [None]
    for outro in outros:
        if outro.leito != um.leito and outro.lido["nome"] != um.lido["nome"]:
            return um, outro
    raise unittest.SkipTest("sem caso na pasta: dois leitos com "
                            + ", ".join(["nome diferente", *map(repr, expressoes)]))


def gravar(linhas, pasta, nome="evolucoes.txt"):
    arquivo = Path(pasta) / nome
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return arquivo
