"""A rodada inteira do plantão: valida, gera, ajusta, confere e escreve o rascunho do chat.

Recusada (código 2), a pasta de saída fica como estava. Nas outras, a versão anterior vai antes para
historico/<data-hora>/: o Word não tem histórico, e corrigir uma entrega não pode apagar a que já saiu.
"""

import difflib
import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from plantao.clinica.avisos import Aviso, alertas_primeiro
from plantao.clinica.calcular_leito import preparar_plantao
from plantao.clinica.regras_do_plantao import conferir_regras_do_plantao
from plantao.contrato_do_plantao import Plantao, erros_do_contrato
from plantao.documentos.conferir_documentos import conferir_entrega
from plantao.documentos.converter_para_pdf import ConversaoFalhou, converter_para_pdf
from plantao.documentos.formato_do_papel import FOLGA_DE_MEDICAO_CM
from plantao.documentos.guardar_versao_anterior import guardar_versao_anterior
from plantao.documentos.nome_do_arquivo import nome_do_arquivo
from plantao.documentos.paginas_do_pdf import contar_paginas, paginas_em_imagem
from plantao.entrega.mensagem_do_chat import mensagem_do_chat
from plantao.evolucao.texto_da_evolucao import texto_do_plantao
from plantao.evolucao.word_da_evolucao import gerar_word_da_evolucao
from plantao.ficha_cola.caber_em_uma_folha import ajustar_para_uma_folha
from plantao.ficha_cola.contexto_da_ficha import AjusteDaFicha
from plantao.ficha_cola.word_da_ficha import gerar_word_da_ficha

RESOLUCAO_DAS_PAGINAS_DPI = 80
COMECO_DO_LEITO = re.compile(r"LEITO (\S+) —")


class Codigo(IntEnum):
    """Código de saída do comando."""

    CONFERIDA = 0
    RECUSADA = 2
    NAO_COUBE = 3
    REPROVADA = 4


@dataclass(frozen=True)
class Entrega:
    codigo: Codigo
    arquivos: tuple[Path, ...] = ()  # o que se manda ao médico; vazio se a rodada não foi aprovada
    erros: tuple[str, ...] = ()
    avisos: tuple[Aviso, ...] = ()  # os alertas primeiro
    relatorio: str = ""


@dataclass(frozen=True)
class _Arquivos:
    evolucao: Path
    evolucao_pdf: Path
    ficha: Path
    ficha_pdf: Path
    texto: Path
    mensagem: Path

    @classmethod
    def do_plantao(cls, plantao: Plantao, pasta: Path) -> "_Arquivos":
        nomes = [
            nome_do_arquivo(plantao.meta, classe, extensao)
            for classe in ("evolucoes", "ficha-cola")
            for extensao in ("docx", "pdf")
        ]
        return cls(*(pasta / nome for nome in (*nomes, "evolucoes.txt", "mensagem.md")))

    @property
    def para_o_medico(self) -> tuple[Path, ...]:
        return self.evolucao, self.ficha, self.ficha_pdf

    def nomes(self) -> list[str]:
        return [arquivo.name for arquivo in vars(self).values()]


def gerar_entrega(plantao: Plantao | dict[str, Any], pasta: Path, *, ajustar: bool = True) -> Entrega:
    """Sem `ajustar`, a ficha-cola não é encolhida para caber em 1 folha: só medida, e reprovada se passar."""
    if not isinstance(plantao, Plantao):
        if erros := erros_do_contrato(plantao):
            return _recusada("o JSON não passou na validação", erros)
        plantao = Plantao.model_validate(plantao)
    preparado, _ = preparar_plantao(plantao)
    achados = conferir_regras_do_plantao(preparado)
    if erros := [str(achado) for achado in achados if achado.nivel == "erro"]:
        return _recusada("o JSON não passou na validação", erros)
    try:
        ajustes, nao_couberam = ajustar_para_uma_folha(preparado) if ajustar else ({}, [])
    except ConversaoFalhou as falha:
        return _recusada("a ficha-cola não foi ajustada a 1 folha (--sem-ajuste gera sem medir)", [str(falha)])
    avisos_das_regras = [Aviso(achado.leito, achado.texto) for achado in achados]
    return _gerar(preparado, pasta, avisos_das_regras, ajustes, nao_couberam, ajustar)


def _recusada(motivo: str, erros: Sequence[str]) -> Entrega:
    return Entrega(Codigo.RECUSADA, erros=tuple(erros), relatorio="\n- ".join([f"ERRO: {motivo}:", *erros]))


def _gerar(
    plantao: Plantao,
    pasta: Path,
    avisos_das_regras: list[Aviso],
    ajustes: dict[str, AjusteDaFicha],
    nao_couberam: list[str],
    ajustar: bool,
) -> Entrega:
    pasta.mkdir(parents=True, exist_ok=True)
    arquivos = _Arquivos.do_plantao(plantao, pasta)
    historico = guardar_versao_anterior(pasta, arquivos.nomes())
    avisos_do_calculo = _gravar_documentos(plantao, arquivos, ajustes)
    avisos = alertas_primeiro(avisos_das_regras + avisos_do_calculo)
    conferencia = _conferir(plantao, arquivos, medir_com_folga=not ajustar)
    erros = [*conferencia.erros, *(f"leito {leito} não coube em 1 folha" for leito in nao_couberam)]
    mensagem_anterior = _ler_do_historico(historico, arquivos.mensagem.name)
    mensagem = mensagem_do_chat(plantao, avisos, arquivos.para_o_medico, erros, mensagem_anterior)
    arquivos.mensagem.write_text(mensagem, encoding="utf-8")
    return Entrega(
        Codigo.NAO_COUBE if nao_couberam else Codigo.REPROVADA if erros else Codigo.CONFERIDA,
        () if erros else arquivos.para_o_medico,
        tuple(erros),
        tuple(avisos),
        _relatorio(arquivos, avisos, conferencia, historico, nao_couberam),
    )


def _gravar_documentos(plantao: Plantao, arquivos: _Arquivos, ajustes: dict[str, AjusteDaFicha]) -> list[Aviso]:
    """Os dois Word e o texto da evolução; devolve os avisos do cálculo."""
    gerar_word_da_evolucao(plantao, arquivos.evolucao)
    gerar_word_da_ficha(plantao, arquivos.ficha, ajustes)
    texto, avisos = texto_do_plantao(plantao)
    arquivos.texto.write_text(texto, encoding="utf-8")
    return avisos


# ── conferência: PDF, medida e imagens ───────────────────────────────────────


@dataclass(frozen=True)
class _Conferencia:
    erros: list[str]
    avisos: list[str]
    imagens: list[Path]  # páginas para olhar
    falha_do_pdf: str  # vazio quando os PDF saíram


def _conferir(plantao: Plantao, arquivos: _Arquivos, *, medir_com_folga: bool) -> _Conferencia:
    falha_do_pdf = _gerar_pdfs(arquivos)
    erros, avisos = conferir_entrega(arquivos.evolucao, arquivos.ficha, arquivos.ficha_pdf, len(plantao.leitos))
    if medir_com_folga and not falha_do_pdf:
        erros += _erros_da_medida_com_folga(plantao)
    imagens = [] if falha_do_pdf else _paginas_para_olhar(arquivos)
    return _Conferencia(erros, avisos, imagens, falha_do_pdf)


def _gerar_pdfs(arquivos: _Arquivos) -> str:
    """Vazio, ou por que os PDF não saíram; sem o da ficha-cola a conferência reprova."""
    try:
        converter_para_pdf([arquivos.evolucao, arquivos.ficha], arquivos.ficha.parent)
    except ConversaoFalhou as falha:
        return str(falha)
    return ""


def _erros_da_medida_com_folga(plantao: Plantao) -> list[str]:
    with TemporaryDirectory(prefix="plantao-medida-") as temporaria:
        medida = gerar_word_da_ficha(plantao, Path(temporaria, "medida.docx"), folga_no_pe_cm=FOLGA_DE_MEDICAO_CM)
        try:
            (pdf,) = converter_para_pdf([medida], Path(temporaria))
        except ConversaoFalhou as falha:
            return [f"a ficha-cola não foi medida com a folga: {falha}"]
        paginas = contar_paginas(pdf)
    if paginas == len(plantao.leitos):
        return []
    return [
        f"com a folga de medição de {FOLGA_DE_MEDICAO_CM:g} cm (o Word desenha mais alto) a ficha-cola dá "
        f"{paginas} página(s) para {len(plantao.leitos)} leito(s): gere sem --sem-ajuste"
    ]


def _paginas_para_olhar(arquivos: _Arquivos) -> list[Path]:
    pasta = arquivos.ficha.parent / "paginas"
    return [
        imagem
        for pdf in (arquivos.evolucao_pdf, arquivos.ficha_pdf)
        for imagem in paginas_em_imagem(pdf, pasta, dpi=RESOLUCAO_DAS_PAGINAS_DPI)
    ]


# ── versão anterior ──────────────────────────────────────────────────────────


def _ler_do_historico(historico: Path | None, nome: str) -> str:
    """O texto do arquivo na versão anterior; vazio se não há."""
    arquivo = historico / nome if historico else None
    return arquivo.read_text(encoding="utf-8") if arquivo and arquivo.is_file() else ""


def diferencas_por_leito(antes: str, depois: str) -> dict[str, list[str]]:
    """As linhas "-antes" e "+depois" só dos leitos que mudaram; os que saíram vêm no fim."""
    anteriores, atuais = _linhas_por_leito(antes), _linhas_por_leito(depois)
    diferencas = {
        leito: _linhas_diferentes(anteriores.get(leito, []), atuais.get(leito, [])) for leito in atuais | anteriores
    }
    return {leito: linhas for leito, linhas in diferencas.items() if linhas}


def _linhas_por_leito(texto: str) -> dict[str, list[str]]:
    por_leito: dict[str, list[str]] = {}
    do_leito: list[str] = []
    for linha in texto.splitlines():
        if comeco := COMECO_DO_LEITO.match(linha):
            do_leito = por_leito[comeco[1]] = []
        do_leito.append(linha)
    return por_leito


def _linhas_diferentes(antes: list[str], depois: list[str]) -> list[str]:
    diferencas = list(difflib.unified_diff(antes, depois, lineterm="", n=0))
    return [linha for linha in diferencas[2:] if not linha.startswith("@@")]  # as 2 primeiras são o cabeçalho do diff


# ── relatório ────────────────────────────────────────────────────────────────


def _relatorio(
    arquivos: _Arquivos,
    avisos: Sequence[Aviso],
    conferencia: _Conferencia,
    historico: Path | None,
    nao_couberam: Sequence[str],
) -> str:
    linhas = [
        str(arquivos.evolucao),
        str(arquivos.ficha),
        *_relatorio_dos_avisos(avisos),
        *_relatorio_da_conferencia(conferencia),
        *_relatorio_do_que_mudou(historico, arquivos.texto),
        *_relatorio_do_que_nao_coube(nao_couberam),
        f"Rascunho do chat: {arquivos.mensagem}",
    ]
    return "\n".join(linhas)


def _relatorio_dos_avisos(avisos: Sequence[Aviso]) -> list[str]:
    return ["\nRodapé (conferir — fora do bloco):", *(f"- {aviso}" for aviso in avisos)] if avisos else []


def _relatorio_da_conferencia(conferencia: _Conferencia) -> list[str]:
    erros, imagens = conferencia.erros, conferencia.imagens
    linhas = [f"\nConferência: {len(erros)} erro(s)" if erros else "\nConferência: OK"]
    linhas += [f"- ERRO: {erro}" for erro in erros] + [f"- aviso: {aviso}" for aviso in conferencia.avisos]
    if imagens:
        linhas.append(f"- páginas para olhar: {imagens[0].parent} ({len(imagens)} PNG)")
    if conferencia.falha_do_pdf:
        linhas.append(f"AVISO: {conferencia.falha_do_pdf}")
    return linhas


def _relatorio_do_que_mudou(historico: Path | None, texto: Path) -> list[str]:
    anterior = _ler_do_historico(historico, texto.name)
    if not anterior:
        return []
    mudou = diferencas_por_leito(anterior, texto.read_text(encoding="utf-8"))
    resumo = ", ".join(f"L{leito} ({len(linhas)} linha(s))" for leito, linhas in mudou.items())
    relatorio = [f"\nVersão anterior guardada em {historico}. Mudou: {resumo or 'nada no texto da evolução'}"]
    for leito, linhas in mudou.items():
        relatorio += [f"  L{leito}:", *(f"    {linha}" for linha in linhas)]
    return relatorio


def _relatorio_do_que_nao_coube(leitos: Sequence[str]) -> list[str]:
    if not leitos:
        return []
    return [
        f"\nERRO: leito(s) {', '.join(leitos)} não couberam em 1 folha nem em 9 pt sem anotações. A prescrição não "
        "perde item: encurte o texto das pendências e dos exames desses leitos e gere de novo."
    ]
