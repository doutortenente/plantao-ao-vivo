"""Compara o documento gerado com o que o médico entregou: `python -m testes.comparar_com_a_entrega ENTREGUE GERADO`.

Lê Word (evolução, ficha-cola e admissão), PDF da ficha-cola e planilha de exames. O entregue só é lido.
O único ajuste no texto é aparar as pontas e juntar espaços repetidos.
"""
import re
from collections import Counter, defaultdict
from collections.abc import Iterator, Sequence
from difflib import SequenceMatcher
from itertools import zip_longest
from pathlib import Path
from typing import Annotated, Literal

import docx
import openpyxl
import pymupdf
import typer
from docx.blkcntnr import BlockItemContainer
from docx.document import Document
from docx.styles.style import BaseStyle
from docx.text.paragraph import Paragraph
from docx.text.run import Run
from pydantic import BaseModel, TypeAdapter

Textos = dict[tuple[str, str], list[str]]

COLUNAS_DA_FICHA = (
    ("CONTROLES", "BALANÇO", "LABORATÓRIO"),
    ("PRESCRIÇÃO", "INFUSÕES E TERAPIAS", "POR SISTEMAS"),
    ("PENDÊNCIAS", "SE NECESSÁRIO", "ACM", "SUSPENSOS", "EXAMES", "ANOTAÇÕES / NOVOS EXAMES",
     "INTERCORRÊNCIAS, CONDUTAS E PASSAGEM"),
)
TITULOS_DO_WORD = (
    *(titulo for coluna in COLUNAS_DA_FICHA for titulo in coluna), "EXAME FÍSICO", "ALERGIA",
    "SINAIS VITAIS", "EVOLUÇÃO / EVENTOS", "IMPRESSÃO / PROBLEMAS ATIVOS", "PLANO TERAPÊUTICO E CONDUTAS",
    "ADMISSÃO (", "HPMA:", "ANTECEDENTES:", "MEDICAMENTOS DE USO DOMICILIAR:", "DISPOSITIVOS:", "USO:",
    "EXAMES COMPLEMENTARES:",
)
BLOCOS_DA_ABA = ("CULTURAS", "PENDENTES NO SITE")
# "LEITO 02  NOME" na evolução e na ficha, "02 - NOME" na admissão e na evolução completa do médico
LEITO = re.compile(r"LEITO (\d\d)\b|(\d\d) - [A-ZÀ-Ý ]+$")
LEITO_DA_ABA = re.compile(r"L(\d\d) ")
FOLGA_EM_PONTOS = 4  # menor que o recuo da linha quebrada da coluna 3, que pode começar por "ACM" sem ser título


class Diferenca(BaseModel):
    """Formato de `diferencas_aceitas.json`. `documento` é o nome do arquivo entregue."""
    documento: str
    leito: str
    secao: str
    na_entrega: str
    no_gerado: str
    motivo: Literal["", "editado_a_mao", "regra_mudou_depois", "entrega_leu_errado", "celula_duvidosa",
                    "formato_completo_do_medico", "diferenca_conhecida"] = ""
    fonte: str = ""
    depois_de: str = ""  # no PDF, as palavras logo antes: a diferença lá é por palavra e não diz sozinha onde está

    @property
    def chave(self) -> tuple[str, ...]:
        return self.documento, self.leito, self.secao, self.na_entrega, self.no_gerado


LISTA_DE_DIFERENCAS = TypeAdapter(list[Diferenca])


def ler_diferencas(arquivo: Path) -> list[Diferenca]:
    return LISTA_DE_DIFERENCAS.validate_json(arquivo.read_bytes())


def diferencas(entregue: Path, gerado: Path, aceitas: Sequence[Diferenca] = ()) -> list[Diferenca]:
    """O que difere e não está nas aceitas. Aceita sem motivo ou sem fonte não vale, e cada uma vale para uma só."""
    restantes = Counter(aceita.chave for aceita in aceitas if aceita.motivo and aceita.fonte)
    sobram = []
    for diferenca in _todas_as_diferencas(entregue, gerado):
        if restantes[diferenca.chave]:
            restantes[diferenca.chave] -= 1
        else:
            sobram.append(diferenca)
    return sobram


def _todas_as_diferencas(entregue: Path, gerado: Path) -> Iterator[Diferenca]:
    extensoes = {entregue.suffix, gerado.suffix}
    antes, depois = texto_por_leito_e_secao(entregue), texto_por_leito_e_secao(gerado)
    if len(extensoes) == 1:  # o PDF é lido por coluna e o Word na ordem do arquivo: a ordem só se compara entre iguais
        comuns = antes.keys() & depois.keys()
        antes["documento", "ORDEM"], depois["documento", "ORDEM"] = (
            [" ".join(chave) for chave in textos if chave in comuns] for textos in (antes, depois))
    for leito, secao in dict.fromkeys([*antes, *depois]):
        for diferenca in _trechos_diferentes(
                antes.get((leito, secao), []), depois.get((leito, secao), []), por_palavra=".pdf" in extensoes):
            yield Diferenca(documento=entregue.name, leito=leito, secao=secao, **diferenca)
    if extensoes == {".docx"}:
        yield from _diferencas_de_negrito(entregue, gerado)


def _trechos_diferentes(antes: list[str], depois: list[str], por_palavra: bool) -> Iterator[dict[str, str]]:
    if por_palavra:
        antes, depois = " ".join(antes).split(), " ".join(depois).split()
    for tipo, i1, i2, j1, j2 in SequenceMatcher(None, antes, depois, autojunk=False).get_opcodes():
        if tipo == "equal":
            continue
        saem, entram = antes[i1:i2], depois[j1:j2]
        if por_palavra:
            yield {"na_entrega": " ".join(saem), "no_gerado": " ".join(entram),
                   "depois_de": " ".join(antes[max(i1 - 6, 0):i1])}
        elif not saem or not entram or len(saem) == len(entram):
            for na_entrega, no_gerado in zip_longest(saem, entram, fillvalue=""):
                yield {"na_entrega": na_entrega, "no_gerado": no_gerado}
        else:
            yield {"na_entrega": "\n".join(saem), "no_gerado": "\n".join(entram)}


def _diferencas_de_negrito(entregue: Path, gerado: Path) -> Iterator[Diferenca]:
    """Só nas linhas de texto igual; a de texto diferente já saiu como diferença de texto."""
    antes, depois = (texto_por_leito_e_secao(arquivo, com_negrito=True) for arquivo in (entregue, gerado))
    for leito, secao in (chave for chave in antes if chave in depois):
        linhas = antes[leito, secao], depois[leito, secao]
        sem_marca = [[linha.replace("**", "") for linha in lado] for lado in linhas]
        for bloco in SequenceMatcher(None, *sem_marca, autojunk=False).get_matching_blocks():
            for na_entrega, no_gerado in zip(linhas[0][bloco.a:bloco.a + bloco.size],
                                             linhas[1][bloco.b:bloco.b + bloco.size]):
                if na_entrega != no_gerado:
                    yield Diferenca(documento=entregue.name, leito=leito, secao=f"{secao} (negrito)",
                                    na_entrega=na_entrega, no_gerado=no_gerado)


def texto_por_leito_e_secao(arquivo: Path, com_negrito: bool = False) -> Textos:
    """(leito, seção) → linhas no Word e na planilha, palavras no PDF. Todo o texto do arquivo está em alguma seção.

    `com_negrito` só vale no Word: marca o trecho em negrito com `**`.
    """
    match arquivo.suffix:
        case ".docx":
            textos = _texto_do_word(arquivo, com_negrito)
        case ".pdf":
            textos = _texto_da_ficha_em_pdf(arquivo)
        case ".xlsx":
            textos = _texto_da_planilha(arquivo)
        case _:
            raise ValueError(f"{arquivo.name}: só .docx, .pdf da ficha-cola e .xlsx")
    if not any(leito.isdigit() for leito, _ in textos):
        raise ValueError(f"{arquivo.name}: nenhum leito achado")
    return dict(textos)


def _aparar(texto: str) -> str:
    return " ".join(texto.split())


# Word

def _texto_do_word(arquivo: Path, com_negrito: bool) -> Textos:
    textos: Textos = defaultdict(list)
    leito, secao = "", "CABEÇALHO"
    for linha, com_marca in _linhas_do_word(docx.Document(str(arquivo))):
        if achado := LEITO.match(linha):
            leito, secao = achado[achado.lastindex], "CABEÇALHO"
        elif titulo := max((t for t in TITULOS_DO_WORD if linha.upper().startswith(t)), key=len, default=""):
            secao = titulo.strip(" (:")
        if linha:
            textos[leito, secao].append(com_marca if com_negrito else linha)
    return textos


def _linhas_do_word(bloco: Document | BlockItemContainer) -> Iterator[tuple[str, str]]:
    for item in bloco.iter_inner_content():
        if isinstance(item, Paragraph):
            yield _aparar(item.text), _aparar(_marcar_negrito(item))
            continue
        for linha in item.rows:
            for celula in dict.fromkeys(linha.cells):  # a célula mesclada vem repetida, uma vez por coluna
                texto = _aparar(celula.text)
                if LEITO.match(texto):  # na ficha, "LEITO" e o número são dois parágrafos da mesma célula
                    yield texto, texto
                else:
                    yield from _linhas_do_word(celula)


def _marcar_negrito(paragrafo: Paragraph) -> str:
    partes: list[tuple[bool, str]] = []
    for item in paragrafo.iter_inner_content():
        for trecho in [item] if isinstance(item, Run) else item.runs:
            negrito = _em_negrito(trecho, paragrafo)
            if partes and (partes[-1][0] == negrito or not trecho.text.strip()):
                partes[-1] = partes[-1][0], partes[-1][1] + trecho.text
            else:
                partes.append((negrito, trecho.text))
    return "".join(re.sub(r"\S(?:.*\S)?", r"**\g<0>**", texto, count=1, flags=re.DOTALL) if negrito else texto
                   for negrito, texto in partes)


def _em_negrito(trecho: Run, paragrafo: Paragraph) -> bool:
    fontes = trecho.font, *(estilo.font for estilo in (*_heranca(trecho.style), *_heranca(paragrafo.style)))
    return next((fonte.bold for fonte in fontes if fonte.bold is not None), False)


def _heranca(estilo: BaseStyle | None) -> Iterator[BaseStyle]:
    while estilo is not None:
        yield estilo
        estilo = estilo.base_style


# PDF da ficha-cola

def _texto_da_ficha_em_pdf(arquivo: Path) -> Textos:
    textos: Textos = defaultdict(list)
    leito = ""
    with pymupdf.open(arquivo) as documento:
        for pagina in documento:
            if not (caixa := _achar(pagina, "LEITO")):
                textos[leito, "FOLHA SEM LEITO"] += _palavras(pagina, pagina.rect)
                continue
            areas = _areas_da_folha(pagina, caixa[0])
            achado = LEITO.match(" ".join(_palavras(pagina, areas.pop("LEITO"))))
            if not achado:
                raise ValueError(f"{arquivo.name}, página {pagina.number + 1}: sem número na caixa do leito")
            leito = achado[1]
            textos[leito, "CABEÇALHO"] += achado[0].split()
            fora = Counter(_palavras(pagina, pagina.rect)) - Counter(achado[0].split())
            for secao, area in areas.items():
                palavras = _palavras(pagina, area)
                textos[leito, secao] += palavras
                fora -= Counter(palavras)
            if fora:
                textos[leito, "FORA DAS SEÇÕES"] += fora.elements()
    return textos


def _areas_da_folha(pagina: pymupdf.Page, caixa_do_leito: pymupdf.Rect) -> dict[str, pymupdf.Rect]:
    ancoras = [_achar(pagina, coluna[0]) for coluna in COLUNAS_DA_FICHA]
    if not all(ancoras):
        raise ValueError(f"página {pagina.number + 1}: falta título de coluna da ficha-cola")
    topo = min(achados[0].y0 for achados in ancoras)
    esquerdas = [achados[0].x0 - FOLGA_EM_PONTOS for achados in ancoras]
    direitas = [*esquerdas[1:], pagina.rect.x1]
    exame_fisico = _achar(pagina, "EXAME FÍSICO")  # ocupa a largura das duas primeiras colunas, embaixo delas
    fim_das_duas = exame_fisico[0].y0 if exame_fisico else pagina.rect.y1
    alergia = max(r.x0 for r in pagina.search_for("ALERGIA:", clip=(0, 0, pagina.rect.x1, topo))) - FOLGA_EM_PONTOS

    areas = {
        "LEITO": pymupdf.Rect(caixa_do_leito.x0, 0, caixa_do_leito.x1, topo),
        "CABEÇALHO": pymupdf.Rect(caixa_do_leito.x1, 0, alergia, topo),
        "ALERGIA": pymupdf.Rect(alergia, 0, pagina.rect.x1, topo),
    }
    for titulos, x0, x1, fim in zip(COLUNAS_DA_FICHA, esquerdas, direitas, (fim_das_duas, fim_das_duas, pagina.rect.y1)):
        achados = sorted((r.y0, titulo) for titulo in titulos for r in _achar(pagina, titulo)
                         if abs(r.x0 - FOLGA_EM_PONTOS - x0) < FOLGA_EM_PONTOS)
        for (y0, titulo), y1 in zip(achados, [*(y for y, _ in achados[1:]), fim]):
            areas[titulo] = pymupdf.Rect(x0, y0, x1, y1)
    if exame_fisico:
        areas["EXAME FÍSICO"] = pymupdf.Rect(esquerdas[0], fim_das_duas, direitas[1], pagina.rect.y1)
    return areas


def _achar(pagina: pymupdf.Page, titulo: str) -> list[pymupdf.Rect]:
    """`search_for` não diferencia maiúscula de minúscula; o título é sempre em maiúsculas."""
    return [r for r in pagina.search_for(titulo) if pagina.get_textbox(r).strip() == titulo]


def _palavras(pagina: pymupdf.Page, area: pymupdf.Rect) -> list[str]:
    return [palavra[4] for palavra in pagina.get_text("words", clip=area, sort=True)]


# Planilha de exames

def _texto_da_planilha(arquivo: Path) -> Textos:
    textos: Textos = defaultdict(list)
    pasta = openpyxl.load_workbook(arquivo)
    textos["planilha", "ABAS"] = pasta.sheetnames
    for aba in pasta:
        achado = LEITO_DA_ABA.match(aba.title)
        leito = achado[1] if achado else aba.title
        secao, coletas = "CABEÇALHO", {}
        cores = []
        for linha in aba.iter_rows():
            celulas = [celula for celula in linha if celula.value is not None]
            if not celulas:
                textos[leito, secao].append("(linha vazia)")
                continue
            rotulo = _aparar(str(celulas[0].value))
            cores.append(f"cor de {rotulo}: {_cor(celulas[0])}")
            if rotulo == "Exame":
                secao = "EXAMES"
                coletas = {celula.column: _aparar(str(celula.value)) for celula in celulas}
                textos[leito, "COLETAS"] = list(coletas.values())
            elif secao == "EXAMES" and rotulo not in BLOCOS_DA_ABA:
                analito = " ".join(_aparar(str(celula.value)) for celula in celulas if celula.column <= 2)
                textos[leito, secao] += [analito, *(
                    f"{analito} · {coletas.get(celula.column, celula.column_letter)}: {_valor(celula.value)}"
                    for celula in celulas if celula.column > 2)]
            else:
                secao = rotulo if rotulo in BLOCOS_DA_ABA else secao
                textos[leito, secao].append(" | ".join(_valor(celula.value) for celula in celulas))
        larguras = (f"largura da coluna {numero}: {coluna.width:g}" for coluna in aba.column_dimensions.values()
                    for numero in range(coluna.min, coluna.max + 1))
        textos[leito, "FORMATO"] = [f"painel: {aba.freeze_panes}", *larguras, *cores]
    return textos


def _valor(valor: object) -> str:
    """Texto entre aspas e número sem: "1.00" escrito como texto não é igual ao número 1. O xlsx não separa 3 de 3.0."""
    return f"{valor:.15g}" if isinstance(valor, int | float) else repr(_aparar(str(valor)))


def _cor(celula: openpyxl.cell.Cell) -> str:
    return str(celula.fill.fgColor.rgb)[-6:] if celula.fill.fill_type else "nenhuma"  # sem o canal alfa


app = typer.Typer(add_completion=False, pretty_exceptions_show_locals=False)


@app.command()
def comparar(
    entregue: Annotated[Path, typer.Argument(exists=True, dir_okay=False)],
    gerado: Annotated[Path, typer.Argument(exists=True, dir_okay=False)],
    aceitas: Annotated[Path | None, typer.Option(exists=True, dir_okay=False, help="diferencas_aceitas.json")] = None,
    gravar: Annotated[Path | None, typer.Option(help="JSON onde gravar as diferenças que sobraram.")] = None,
) -> None:
    """Lista o que difere entre o entregue e o gerado; sai com 1 se sobrar diferença fora das aceitas."""
    if gravar and ("outputs" in gravar.resolve().parts or gravar.suffix != ".json"
                   or aceitas and gravar.resolve() == aceitas.resolve()):
        raise typer.BadParameter("--gravar: um .json fora de outputs/ e diferente do --aceitas")
    try:
        sobram = diferencas(entregue, gerado, ler_diferencas(aceitas) if aceitas else [])
    except ValueError as erro:  # arquivo que não dá para comparar sai com 2, para não parecer diferença
        raise typer.BadParameter(str(erro)) from erro
    for diferenca in sobram:
        onde = f"  (depois de: {diferenca.depois_de})" if diferenca.depois_de else ""
        typer.echo(f"leito {diferenca.leito} · {diferenca.secao}{onde}\n"
                   f"  entregue: {diferenca.na_entrega}\n  gerado:   {diferenca.no_gerado}")
    if gravar:
        gravar.parent.mkdir(parents=True, exist_ok=True)
        gravar.write_bytes(LISTA_DE_DIFERENCAS.dump_json(sobram, indent=2))
    typer.echo(f"{len(sobram)} diferenças")
    raise typer.Exit(1 if sobram else 0)


if __name__ == "__main__":
    app()
