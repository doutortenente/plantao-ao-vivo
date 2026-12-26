"""Formato efetivo do Word: o do trecho ou do parágrafo, senão o do estilo, senão o da base do estilo."""

from collections import Counter
from collections.abc import Iterable
from itertools import groupby
from typing import Any

from docx.oxml.ns import qn
from docx.shared import Length
from plantoes_reais.diferencas_explicadas import Diferenca

MEDIDAS_DO_PARAGRAFO = {
    "space_before": "espaço antes",
    "space_after": "espaço depois",
    "line_spacing": "entrelinha",
    "left_indent": "recuo da esquerda",
    "first_line_indent": "recuo da primeira linha",
    "keep_with_next": "presa à linha seguinte",
    "page_break_before": "quebra de página antes",
}
FIO = "fio embaixo"
MEDIDAS_DA_FOLHA = (
    "page_width",
    "page_height",
    "orientation",
    "left_margin",
    "right_margin",
    "top_margin",
    "bottom_margin",
    "header_distance",
    "footer_distance",
)

Letra = tuple[bool, str, float]  # negrito, fonte e tamanho em pontos


def primeiro_definido(formatos: Iterable[Any], atributo: str) -> Any:
    return next((valor for formato in formatos if (valor := getattr(formato, atributo)) is not None), None)


def estilo_e_bases(estilo: Any) -> list[Any]:
    return [] if estilo is None else [estilo, *estilo_e_bases(estilo.base_style)]


def letra(trecho: Any, paragrafo: Any) -> Letra:
    estilos = [*estilo_e_bases(trecho.style), *estilo_e_bases(paragrafo.style)]
    fontes = [trecho.font, *(estilo.font for estilo in estilos)]
    return (
        bool(primeiro_definido(fontes, "bold")),
        primeiro_definido(fontes, "name"),
        primeiro_definido(fontes, "size").pt,
    )


def trechos(paragrafo: Any) -> list[tuple[str, Letra]]:
    """Texto e letra, com os trechos vizinhos de mesma letra juntos."""
    com_letra = [(trecho.text, letra(trecho, paragrafo)) for trecho in paragrafo.runs if trecho.text]
    return [
        ("".join(texto for texto, _ in vizinhos), formato)
        for formato, vizinhos in groupby(com_letra, key=lambda trecho: trecho[1])
    ]


def medida(paragrafo: Any, atributo: str) -> Any:
    estilos = [estilo.paragraph_format for estilo in estilo_e_bases(paragrafo.style)]
    return primeiro_definido([paragrafo.paragraph_format, *estilos], atributo)


def medidas(paragrafo: Any) -> dict[str, Any]:
    do_paragrafo = {nome: medida(paragrafo, atributo) for atributo, nome in MEDIDAS_DO_PARAGRAFO.items()}
    return do_paragrafo | {FIO: _fio(paragrafo)}


def _fio(paragrafo: Any) -> dict[str, str] | None:
    elementos = [paragrafo._p, *(estilo.element for estilo in estilo_e_bases(paragrafo.style))]
    fios = [
        fio for elemento in elementos for fio in elemento.iterfind(f"{qn('w:pPr')}/{qn('w:pBdr')}/{qn('w:bottom')}")
    ]
    return dict(fios[0].attrib) if fios else None


def folha(documento: Any) -> dict[str, Any]:
    (secao,) = documento.sections
    return {medida: getattr(secao, medida) for medida in MEDIDAS_DA_FOLHA}


def formatos_diferentes(leito: str, pares: Iterable[tuple[dict[str, Any], dict[str, Any]]]) -> list[Diferenca]:
    """De cada par (medidas no gerado, medidas no entregue), o que difere, somado: "fio embaixo: sim em 6 linha(s)"."""
    contagem = Counter(
        (nome, _em_palavras(gerado[nome]), _em_palavras(entregue[nome]))
        for gerado, entregue in pares
        for nome in gerado
        if gerado[nome] != entregue[nome]
    )
    return [
        (leito, lado, f"{nome}: {valor} em {vezes} linha(s)")
        for (nome, no_gerado, no_entregue), vezes in contagem.items()
        for lado, valor in (("gerado", no_gerado), ("entregue", no_entregue))
    ]


def _em_palavras(valor: Any) -> str:
    if isinstance(valor, Length):
        return f"{valor.pt:g} pt".replace(".", ",")
    if isinstance(valor, float):
        return f"{valor:g}".replace(".", ",")
    return "sim" if valor else "não"
