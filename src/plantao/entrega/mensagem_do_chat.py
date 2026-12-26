"""Rascunho do chat (mensagem.md): o que saiu, os alertas, o que conferir e as metas da conduta.

O alerta sai uma vez só: o que já foi dado numa entrega do mesmo plantão não volta. De outro plantão, ou de rodada
reprovada, voltam todos. As últimas linhas são comentários HTML, que não aparecem no markdown: os alertas já dados em
todas as rodadas entregues e o plantão.
"""

import json
import re
from collections.abc import Iterator, Sequence
from pathlib import Path

from plantao.contrato_do_plantao import Leito, Meta, Plantao

TITULO_DE_ERRO = "**Não entregar ainda: a conferência achou erro**"
TITULO_DOS_ALERTAS = "**Alertas**"
MARCA_DE_ALERTA = "ALERTA: "

ALERTAS_GUARDADOS = re.compile(r"^<!-- alertas já dados: (\[.*\]) -->$", re.M)

META_NUMERICA = re.compile(r"\bmeta\b|\balvo\b|[<>]=?\s*\d|[≥≤]\s*\d", re.I)
TEMA_E_ORDEM = re.compile(r"\s*\d+\.\s*([^:]+):\s*(.*)")  # "2. Renal: meta diurese >= 0,5 ml/kg/h"


def mensagem_do_chat(
    plantao: Plantao,
    avisos: Sequence[str],
    arquivos: Sequence[Path],
    erros: Sequence[str] = (),
    mensagem_anterior: str = "",
) -> str:
    """`avisos` vêm como "L04: texto" ou "L04: ALERTA: texto"; `mensagem_anterior` é a da versão que foi refeita."""
    para_conferir = _itens_por_leito(avisos)
    n_itens = sum(map(len, para_conferir.values())) + len(erros)
    alertas = _alertas(plantao, avisos)
    ja_dados = _alertas_ja_dados(mensagem_anterior, plantao.meta)
    dados_ate_agora = ja_dados if erros else list(dict.fromkeys(ja_dados + alertas))  # a reprovada não chega a ele
    secoes = [
        [_o_que_saiu(len(plantao.leitos), arquivos, n_itens)],
        _secao(TITULO_DE_ERRO, erros),
        _secao(TITULO_DOS_ALERTAS, _alertas_novos(alertas, ja_dados)),
        _secao("**Conferir**", [f"{leito}: {'; '.join(itens)}" for leito, itens in para_conferir.items()]),
        _secao("**Conduta (metas)**", [meta for leito in plantao.leitos for meta in _metas_da_conduta(leito)]),
        [*_comentario_dos_alertas(dados_ate_agora), _identificacao(plantao.meta)],
    ]
    return "\n\n".join("\n".join(secao) for secao in secoes if secao) + "\n"


def _o_que_saiu(n_leitos: int, arquivos: Sequence[Path], n_itens: int) -> str:
    leitos = "1 leito" if n_leitos == 1 else f"{n_leitos} leitos"
    itens = "1 item" if n_itens == 1 else f"{n_itens} itens"
    nomes = ", ".join(arquivo.name for arquivo in arquivos)
    return f"Saíram a evolução e a ficha-cola de {leitos} ({nomes}); {itens} para conferir."


def _secao(titulo: str, itens: Sequence[str]) -> list[str]:
    return [titulo, *(f"- {item}" for item in itens)] if itens else []


def _itens_por_leito(avisos: Sequence[str]) -> dict[str, list[str]]:
    """O que não é alerta, na ordem em que cada leito aparece."""
    itens: dict[str, list[str]] = {}
    for aviso in avisos:
        leito, _, texto = aviso.partition(": ")
        if not texto.startswith(MARCA_DE_ALERTA):
            itens.setdefault(leito, []).append(texto)
    return itens


def _identificacao(meta: Meta) -> str:
    return f"<!-- plantão: {meta.unidade} {meta.data} {meta.turno} -->"


# ── alertas ──────────────────────────────────────────────────────────────────


def _alertas(plantao: Plantao, avisos: Sequence[str]) -> list[str]:
    """Os do cálculo e depois os escritos no JSON, sem repetição."""
    marca = f": {MARCA_DE_ALERTA}"
    do_calculo = [aviso.replace(marca, ": ", 1) for aviso in avisos if marca in aviso]
    do_medico = [f"L{leito.leito}: {alerta}" for leito in plantao.leitos for alerta in leito.alertas]
    return list(dict.fromkeys(do_calculo + do_medico))


def _alertas_novos(alertas: Sequence[str], ja_dados: Sequence[str]) -> list[str]:
    novos = [alerta for alerta in alertas if alerta not in ja_dados]
    repetidos = len(alertas) - len(novos)
    nota = [f"({repetidos} alerta(s) já dado(s) na entrega anterior, não repetidos)"] if repetidos else []
    return novos + nota


def _alertas_ja_dados(mensagem_anterior: str, meta: Meta) -> list[str]:
    guardados = ALERTAS_GUARDADOS.search(mensagem_anterior)
    if not guardados or _identificacao(meta) not in mensagem_anterior:
        return []
    return json.loads(guardados[1])


def _comentario_dos_alertas(alertas: Sequence[str]) -> list[str]:
    """Em JSON, numa linha só; o ">" vai escapado para um "-->" do texto não fechar o comentário."""
    em_json = json.dumps(alertas, ensure_ascii=False).replace(">", r"\u003e")
    return [f"<!-- alertas já dados: {em_json} -->"] if alertas else []


# ── conduta ──────────────────────────────────────────────────────────────────


def _metas_da_conduta(leito: Leito) -> Iterator[str]:
    """As ordens com meta numérica, cada uma com o tema do item em que está."""
    tema = ""
    for linha in leito.conduta:
        if com_tema := TEMA_E_ORDEM.fullmatch(linha):
            tema, ordem = com_tema.groups()
        else:
            ordem = linha.strip().lstrip("- ").rstrip(";")
        if META_NUMERICA.search(ordem):
            yield f"L{leito.leito} {tema}: {ordem}".replace(" :", ":")
