"""Word da nota de admissão, no formato das evoluções dele: A4, Times New Roman 10, negrito só nos rótulos.

A página e os estilos ("Rótulo", em negrito, e "Plano", que não se parte entre páginas) vêm do modelo do Word.
"""

import re
import shutil
from datetime import datetime
from pathlib import Path

from docx import Document

from plantao.documentos.conferir_documentos import conferir_word
from plantao.documentos.converter_para_pdf import ConversaoFalhou, converter_para_pdf

MODELO = Path(__file__).parents[1] / "modelos" / "modelo-admissao.docx"
ESTILO_DO_ROTULO = "Rótulo"
ESTILO_DO_PLANO = "Plano"

SINAIS_VITAIS = "Sinais Vitais admissão:"
EXAMES = "Exames Complementares:"
PLANO = "Plano terapêutico e Condutas:"
SECOES = frozenset({"Dispositivos:", "Uso:", SINAIS_VITAIS, "Exame Físico Geral:", EXAMES, PLANO})
LINHAS_DO_CABECALHO = 2

# O que sai em negrito no começo da linha, em cada seção. None é o que vem antes da primeira seção.
ROTULO_NA_SECAO = {
    None: re.compile(r"(Admissão \([^)]*\)|HPMA|Antecedentes|Medicamentos de uso domiciliar|ALERGIAS):"),
    SINAIS_VITAIS: re.compile(r"[^:]{1,10}:"),
    EXAMES: re.compile(r"- [^:]{1,80}:"),
    PLANO: re.compile(r"\d+\. [^:]{1,40}:|\d+\. .*"),  # sistema sem dois-pontos: a linha inteira
}

NUMERO_DO_LEITO = re.compile(r"\s*(\d{1,3})\s*[-–—]")
UTI_E_DATA = re.compile(r"UTI\s*(\d+)\s*[-–—]\s*(\d{2})[-/](\d{2})[-/](\d{2,4})")
CAMPO_SEM_DADO = re.compile(r"(?<!\w)\?(?!\w)|\.\.\.|…|\[ \]|não informado")


class NotaRecusada(ValueError):
    """A nota não pode virar Word: cabeçalho fora do modelo ou marca no lugar de um dado que falta."""


def gerar_word_da_admissao(nota: str, pasta: Path) -> Path:
    """Grava "DD-MM-AA-utiN-admissao-leitoLL.docx" em `pasta`; a versão anterior vai para historico/<data-hora>/."""
    linhas = nota.rstrip().split("\n")
    destino = pasta / _nome_do_arquivo(linhas)
    if erros := _campos_sem_dado(linhas):
        raise NotaRecusada("\n".join(erros))
    pasta.mkdir(parents=True, exist_ok=True)
    _guardar_versao_anterior(destino)
    _escrever(linhas, destino)
    return destino


def conferir_admissao(docx: Path) -> list[str]:
    """Erros de fonte, tamanho, cor e texto. Deixa o PDF ao lado do Word, para contar e olhar as páginas."""
    linhas = [paragrafo.text for paragrafo in Document(str(docx)).paragraphs]
    erros = conferir_word(docx, evolucao=True) + [f"{docx.name}: {erro}" for erro in _campos_sem_dado(linhas)]
    try:
        converter_para_pdf([docx], docx.parent)
    except ConversaoFalhou as falha:
        erros.append(f"{docx.name}: sem PDF não dá para contar as páginas: {falha}")
    return erros


def _nome_do_arquivo(linhas: list[str]) -> str:
    cabecalho = [linha for linha in linhas if linha.strip()][:LINHAS_DO_CABECALHO]
    leito = NUMERO_DO_LEITO.match(cabecalho[0]) if cabecalho else None
    uti_e_data = UTI_E_DATA.search(cabecalho[-1]) if len(cabecalho) == LINHAS_DO_CABECALHO else None
    if not (leito and uti_e_data):
        raise NotaRecusada("cabeçalho fora do modelo ('LL - NOME' e 'ADMISSÃO UTI N - DD-MM-AA')")
    uti, dia, mes, ano = uti_e_data.groups()
    return f"{dia}-{mes}-{ano[-2:]}-uti{uti}-admissao-leito{leito[1].zfill(2)}.docx"


def _campos_sem_dado(linhas: list[str]) -> list[str]:
    return [f"campo sem dado fica só com o rótulo: {linha[:80]}" for linha in linhas if CAMPO_SEM_DADO.search(linha)]


def _guardar_versao_anterior(docx: Path) -> None:
    anteriores = [arquivo for arquivo in (docx, docx.with_suffix(".pdf")) if arquivo.exists()]
    if not anteriores:
        return
    historico = docx.parent / "historico" / f"{datetime.now():%Y-%m-%d_%H%M%S-%f}"
    historico.mkdir(parents=True)
    for arquivo in anteriores:
        shutil.move(arquivo, historico / arquivo.name)


def _escrever(linhas: list[str], destino: Path) -> None:
    documento = Document(str(MODELO))
    secao = None
    faltam_do_cabecalho = LINHAS_DO_CABECALHO
    for linha in linhas:
        if linha.strip() in SECOES:
            secao = linha = linha.strip()
            rotulo = linha
        elif linha.strip() and faltam_do_cabecalho:
            faltam_do_cabecalho -= 1
            rotulo = linha
        else:
            rotulo = _rotulo(linha, secao)
        paragrafo = documento.add_paragraph(style=ESTILO_DO_PLANO if secao == PLANO else None)
        if rotulo:
            paragrafo.add_run(rotulo, style=ESTILO_DO_ROTULO)
        if resto := linha[len(rotulo) :]:
            paragrafo.add_run(resto)
    documento.save(str(destino))


def _rotulo(linha: str, secao: str | None) -> str:
    """O começo da linha que sai em negrito; vazio se a linha não tem rótulo."""
    if linha.startswith("Paciente de"):
        return linha
    padrao = ROTULO_NA_SECAO.get(secao)
    achado = padrao.match(linha) if padrao else None
    return achado[0] if achado else ""
