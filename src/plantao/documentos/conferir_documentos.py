"""Confere a entrega pronta: fonte, tamanho, cor e texto proibido nos Word, e uma folha por leito na ficha-cola."""

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from docx import Document
from docx.document import Document as Documento
from docx.enum.style import WD_STYLE_TYPE
from docx.opc.constants import RELATIONSHIP_TYPE as TIPO
from docx.oxml.ns import qn

from plantao.documentos.formato_do_papel import (
    FONTE,
    PRETO,
    TAMANHOS_APROVADOS_NA_EVOLUCAO,
    TAMANHOS_APROVADOS_NA_FICHA,
)
from plantao.documentos.paginas_do_pdf import contar_paginas

CINZA_PRETO_OU_BRANCO = re.compile(r"auto|([0-9A-Fa-f]{2})\1\1")
MARCA_TEXTO_SEM_COR = {"none", "black", "white", "lightGray", "darkGray"}
TRAVESSAO_ENTRE_NUMEROS = re.compile(r"\d\s*[–—]\s*\d")
SETA_PARA_CIMA_OU_PARA_BAIXO = re.compile(r"[↑↓]")
NOTA_DE_LEITURA = re.compile(r"(?i)ileg[ií]ve(l|is)|rasurad|n[ãa]o\s+registrad")

# Sem fonte ou tamanho em lugar nenhum do arquivo, o Word usa Times New Roman 10.
FONTE_DO_WORD = "Times New Roman"
TAMANHO_DO_WORD = 10.0

ElementoXml = Any  # o lxml não tem tipos


def conferir_word(caminho: Path, *, evolucao: bool) -> list[str]:
    """Erros de fonte, tamanho, cor e texto da evolução ou, com `evolucao=False`, da ficha-cola."""
    documento = Document(str(caminho))
    erros = [*_erros_de_letra(documento, evolucao), *_erros_de_fundo_e_fio(documento)]
    erros += [erro for texto in _paragrafos(documento) for erro in _erros_de_texto(texto, evolucao)]
    return [f"{caminho.name}: {erro}" for erro in erros]


def conferir_entrega(evolucoes: Path, ficha: Path, ficha_pdf: Path, n_leitos: int) -> tuple[list[str], list[str]]:
    """Erros (a entrega não pode sair) e avisos dos dois Word e do PDF da ficha-cola."""
    erros = conferir_word(evolucoes, evolucao=True) + conferir_word(ficha, evolucao=False)
    erros += _erros_do_pdf_da_ficha(ficha, ficha_pdf, n_leitos)
    avisos = [
        f"{caminho.name}: seta → no texto: {texto[:80]}"
        for caminho in (evolucoes, ficha)
        for texto in _paragrafos(Document(str(caminho)))
        if "→" in texto
    ]
    return erros, avisos


def _erros_do_pdf_da_ficha(ficha: Path, ficha_pdf: Path, n_leitos: int) -> list[str]:
    if not ficha_pdf.is_file():
        return [f"{ficha_pdf.name} não existe: sem PDF não dá para contar as folhas"]
    if ficha_pdf.stat().st_mtime < ficha.stat().st_mtime:
        return [f"{ficha_pdf.name} é de uma versão anterior da ficha-cola: converta o Word de novo"]
    paginas = contar_paginas(ficha_pdf)
    if paginas != n_leitos:
        return [f"ficha-cola com {paginas} página(s) para {n_leitos} leito(s): tem de ser 1 folha por leito"]
    return []


def _partes(documento: Documento) -> list[ElementoXml]:
    """O corpo e todos os cabeçalhos e rodapés, inclusive os da primeira página e das pares."""
    ligadas = documento.part.rels.values()
    return [
        documento.element.body,
        *(ligada.target_part.element for ligada in ligadas if ligada.reltype in (TIPO.HEADER, TIPO.FOOTER)),
    ]


def _elementos(documento: Documento, marca: str) -> Iterator[ElementoXml]:
    for parte in _partes(documento):
        yield from parte.iter(qn(marca))


def _paragrafos(documento: Documento) -> Iterator[str]:
    """Texto de cada parágrafo, inclusive em tabela, caixa de texto, cabeçalho e rodapé."""
    for paragrafo in _elementos(documento, "w:p"):
        yield _texto(paragrafo)


def _texto(elemento: ElementoXml) -> str:
    return "".join(texto.text or "" for texto in elemento.iter(qn("w:t")))


def _erros_de_texto(texto: str, evolucao: bool) -> Iterator[str]:
    trecho = texto[:80]
    if "(revisar)" in texto.lower():
        yield f'"(revisar)" no texto: {trecho}'
    if TRAVESSAO_ENTRE_NUMEROS.search(texto):
        yield f'travessão entre números (use " - "): {trecho}'
    if evolucao and SETA_PARA_CIMA_OU_PARA_BAIXO.search(texto):
        yield f"seta ↑/↓ no texto: {trecho}"
    if evolucao and NOTA_DE_LEITURA.search(texto):
        yield f"nota de leitura no texto (vai no Conferir do chat): {trecho}"


def _erros_de_letra(documento: Documento, evolucao: bool) -> Iterator[str]:
    fontes: set[str] = set()
    tamanhos: set[float] = set()
    coloridos = 0
    for trecho in _elementos(documento, "w:r"):
        if not _texto(trecho):
            continue
        formatos = _formatos_do_trecho(documento, trecho)
        fontes |= _fontes(formatos)
        tamanhos.add(_tamanho(formatos))
        coloridos += _valor(formatos, "w:color", "w:val") not in (None, "auto", PRETO)
    aprovados = TAMANHOS_APROVADOS_NA_EVOLUCAO if evolucao else TAMANHOS_APROVADOS_NA_FICHA

    if fontes_do_normal := _fontes(_formatos_do_estilo(documento, None, WD_STYLE_TYPE.PARAGRAPH)) - {FONTE}:
        yield f"estilo Normal em {', '.join(sorted(fontes_do_normal))}, não {FONTE}"
    if fontes - {FONTE}:
        yield f"fonte fora do padrão: {', '.join(sorted(fontes - {FONTE}))}"
    if tamanhos - aprovados:
        lista = ", ".join(f"{tamanho:g} pt" for tamanho in sorted(tamanhos - aprovados))
        yield f"tamanho fora da lista aprovada: {lista}"
    if coloridos:
        yield f"{coloridos} trecho(s) com cor (destaque é só negrito)"


def _formatos_do_trecho(documento: Documento, trecho: ElementoXml) -> list[ElementoXml]:
    """Os `w:rPr` que valem para o trecho, do mais forte ao mais fraco: ele mesmo, estilos, padrão do documento."""
    paragrafo = next(trecho.iterancestors(qn("w:p")))
    tabela = next(trecho.iterancestors(qn("w:tbl")), None)
    formatos = [trecho.find(qn("w:rPr"))]
    if estilo_do_trecho := _estilo_de(trecho, "w:rPr/w:rStyle"):
        formatos += _rpr_dos_estilos(documento, estilo_do_trecho, WD_STYLE_TYPE.CHARACTER)
    formatos += _rpr_dos_estilos(documento, _estilo_de(paragrafo, "w:pPr/w:pStyle"), WD_STYLE_TYPE.PARAGRAPH)
    if tabela is not None:
        formatos += _rpr_dos_estilos(documento, _estilo_de(tabela, "w:tblPr/w:tblStyle"), WD_STYLE_TYPE.TABLE)
    return [formato for formato in [*formatos, _padrao_do_documento(documento)] if formato is not None]


def _formatos_do_estilo(documento: Documento, estilo: str | None, tipo: WD_STYLE_TYPE) -> list[ElementoXml]:
    formatos = [*_rpr_dos_estilos(documento, estilo, tipo), _padrao_do_documento(documento)]
    return [formato for formato in formatos if formato is not None]


def _rpr_dos_estilos(documento: Documento, estilo: str | None, tipo: WD_STYLE_TYPE) -> list[ElementoXml]:
    return [elemento.find(qn("w:rPr")) for elemento in _estilo_e_bases(documento, estilo, tipo)]


def _estilo_e_bases(documento: Documento, estilo: str | None, tipo: WD_STYLE_TYPE) -> Iterator[ElementoXml]:
    """O estilo e os que ele herda (`base_style`), do mais próximo ao mais distante; None é o estilo padrão do tipo."""
    atual: Any = documento.styles.get_by_id(estilo, tipo)
    while atual is not None:
        yield atual.element
        atual = getattr(atual, "base_style", None)


def _estilo_de(elemento: ElementoXml, caminho: str) -> str | None:
    marca = elemento.find("/".join(qn(parte) for parte in caminho.split("/")))
    return None if marca is None else marca.get(qn("w:val"))


def _padrao_do_documento(documento: Documento) -> ElementoXml | None:
    return documento.styles.element.find(f"{qn('w:docDefaults')}/{qn('w:rPrDefault')}/{qn('w:rPr')}")


def _valor(formatos: list[ElementoXml], marca: str, *atributos: str) -> str | None:
    """O primeiro atributo preenchido, do formato mais forte ao mais fraco."""
    for formato in formatos:
        elemento = formato.find(qn(marca))
        if elemento is None:
            continue
        for atributo in atributos:
            if valor := elemento.get(qn(atributo)):
                return valor
    return None


def _fontes(formatos: list[ElementoXml]) -> set[str]:
    """Fonte das letras sem acento (ascii) e das acentuadas (hAnsi)."""
    fontes = set()
    for letras in ("w:ascii", "w:hAnsi"):
        do_tema = f"{letras}Theme"  # no mesmo estilo, a fonte do tema vence a escrita pelo nome
        fonte = _valor(formatos, "w:rFonts", do_tema, letras) or FONTE_DO_WORD
        fontes.add(f"fonte do tema ({fonte})" if fonte.startswith(("minor", "major")) else fonte)
    return fontes


def _tamanho(formatos: list[ElementoXml]) -> float:
    meios_pontos = _valor(formatos, "w:sz", "w:val")
    return float(meios_pontos) / 2 if meios_pontos else TAMANHO_DO_WORD


def _erros_de_fundo_e_fio(documento: Documento) -> Iterator[str]:
    partes = [*_partes(documento), *_estilos_em_uso(documento)]
    coloridos = sum(_tem_fundo_ou_fio_colorido(elemento) for parte in partes for elemento in parte.iter())
    if coloridos:
        yield f"{coloridos} fundo(s) ou fio(s) com cor (no papel, só cinza, preto e branco)"


def _tem_fundo_ou_fio_colorido(elemento: ElementoXml) -> bool:
    if elemento.tag == qn("w:highlight"):
        return elemento.get(qn("w:val")) not in MARCA_TEXTO_SEM_COR
    cores = [elemento.get(qn(atributo)) for atributo in ("w:fill", "w:color")]
    return any(cor is not None and not CINZA_PRETO_OU_BRANCO.fullmatch(cor) for cor in cores)


def _estilos_em_uso(documento: Documento) -> set[ElementoXml]:
    """Os estilos citados no corpo, nos cabeçalhos e nos rodapés, e as bases deles."""
    em_uso: set[ElementoXml] = set()
    for marca, tipo in (
        ("w:pStyle", WD_STYLE_TYPE.PARAGRAPH),
        ("w:rStyle", WD_STYLE_TYPE.CHARACTER),
        ("w:tblStyle", WD_STYLE_TYPE.TABLE),
    ):
        citados = {None, *(citado.get(qn("w:val")) for citado in _elementos(documento, marca))}
        for estilo in citados:
            em_uso.update(_estilo_e_bases(documento, estilo, tipo))
    return em_uso
