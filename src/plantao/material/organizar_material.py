"""Pasta de entrada do plantão: o que é cada arquivo, as folhas em imagem, os laudos em texto e o inventário."""

import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from plantao.documentos.paginas_do_pdf import (
    contar_paginas,
    metades_da_pagina_em_imagem,
    paginas_em_imagem,
    texto_das_paginas,
)
from plantao.material.ler_evolucao_anterior import (
    EXTENSOES_DA_EVOLUCAO,
    EvolucaoAnteriorDoLeito,
    ler_evolucao_anterior,
    linhas_do_arquivo,
)

ARQUIVO_DO_INVENTARIO = "inventario.json"
ARQUIVO_DA_EVOLUCAO = "evolucao_anterior.json"

DPI_DA_FOLHA_INTEIRA = 150
DPI_DAS_METADES = 300  # para ler o manuscrito
DPI_DA_PRESCRICAO = 200

Tipo = Literal["controles", "prescricao", "laboratorio", "evolucao_anterior", "admissao", "outro"]

# A ordem decide quando o nome ou o texto tem mais de uma pista.
PISTAS_NO_NOME: tuple[tuple[Tipo, re.Pattern[str]], ...] = (
    ("evolucao_anterior", re.compile(r"evolu")),
    ("controles", re.compile(r"control|sinais|balan")),
    ("prescricao", re.compile(r"prescri")),
    ("laboratorio", re.compile(r"\blab|exame|laudo")),
    ("admissao", re.compile(r"admiss")),
)
PISTAS_NO_TEXTO: tuple[tuple[Tipo, re.Pattern[str]], ...] = (
    ("admissao", re.compile(r"\bHPMA\b")),  # antes do laboratório: a admissão cita os exames da chegada
    ("controles", re.compile(r"PLANEJAMENTO ASSISTENCIAL|GANHOS|PERDAS")),
    ("prescricao", re.compile(r"PRESCRI")),
    ("laboratorio", re.compile(r"hemoglobina|creatinina|leuc[oó]citos|pot[aá]ssio", re.IGNORECASE)),
)
LEITO_NO_LAUDO = re.compile(r"leito\s*:?\s*(\d{1,3})", re.IGNORECASE)


class ArquivoDoMaterial(BaseModel):
    arquivo: str
    tipo: Tipo
    paginas: int | None = None
    leitos: list[str] | None = None
    saidas: list[str] = Field(default_factory=list)  # relativas à pasta de saída


class DocumentosDoLeito(BaseModel):
    evolucao_anterior: bool = False
    laboratorio: bool = False


class ParDeControles(BaseModel):
    """Duas folhas seguidas são de um leito: sinais vitais e balanço. Qual leito, só a leitura da folha diz."""

    arquivo: str
    paginas: list[int]
    leito: str = "?"


class Inventario(BaseModel):
    arquivos: list[ArquivoDoMaterial] = Field(default_factory=list)
    leitos: dict[str, DocumentosDoLeito] = Field(default_factory=dict)
    pares_de_controles: list[ParDeControles] = Field(default_factory=list)
    avisos: list[str] = Field(default_factory=list)

    def documentos_do_leito(self, numero: str) -> DocumentosDoLeito:
        return self.leitos.setdefault(numero, DocumentosDoLeito())


def classificar_arquivo(caminho: Path) -> Tipo:
    """Tipo pelo nome; sem pista no nome, pelo texto da 1ª página do PDF. Word ou .txt sem pista é evolução."""
    if tipo := _primeira_pista(PISTAS_NO_NOME, caminho.name.lower()):
        return tipo
    if _e_pdf(caminho):
        return _primeira_pista(PISTAS_NO_TEXTO, texto_das_paginas(caminho)[0]) or "outro"
    return "evolucao_anterior" if caminho.suffix.lower() in (".docx", ".txt") else "outro"


def organizar_material(entrada: Path, saida: Path) -> Inventario:
    """Grava em `saida` as imagens, os textos, evolucao_anterior.json e inventario.json."""
    saida.mkdir(parents=True, exist_ok=True)
    inventario = Inventario()
    evolucoes: dict[str, EvolucaoAnteriorDoLeito] = {}
    for caminho in sorted(p for p in entrada.iterdir() if p.is_file() and not p.name.startswith(".")):
        item = ArquivoDoMaterial(arquivo=caminho.name, tipo=classificar_arquivo(caminho))
        inventario.arquivos.append(item)
        if _e_pdf(caminho):
            _organizar_pdf(caminho, item, saida, inventario)
        elif _e_evolucao_em_texto(item):
            _juntar_evolucao(caminho, item, evolucoes, inventario)
    if any(ARQUIVO_DA_EVOLUCAO in item.saidas for item in inventario.arquivos):
        por_leito = {numero: evolucao.model_dump(exclude_none=True) for numero, evolucao in evolucoes.items()}
        _gravar_json(saida / ARQUIVO_DA_EVOLUCAO, por_leito)
    inventario.avisos += _avisos_do_que_falta(inventario)
    _gravar_json(saida / ARQUIVO_DO_INVENTARIO, inventario.model_dump(exclude_none=True))
    return inventario


def _primeira_pista(pistas: tuple[tuple[Tipo, re.Pattern[str]], ...], texto: str) -> Tipo | None:
    return next((tipo for tipo, pista in pistas if pista.search(texto)), None)


def _e_pdf(caminho: Path) -> bool:
    return caminho.suffix.lower() == ".pdf"


def _e_evolucao_em_texto(item: ArquivoDoMaterial) -> bool:
    """Word ou texto de evolução ou de admissão: a admissão é a evolução anterior do leito novo."""
    return item.tipo in ("evolucao_anterior", "admissao") and item.arquivo.lower().endswith(EXTENSOES_DA_EVOLUCAO)


def _organizar_pdf(pdf: Path, item: ArquivoDoMaterial, saida: Path, inventario: Inventario) -> None:
    item.paginas = contar_paginas(pdf)
    gravados: list[Path] = []
    if item.tipo == "controles":
        gravados = _imagens_dos_controles(pdf, saida / item.tipo / pdf.stem)
        _parear_folhas_de_controle(item.arquivo, item.paginas, inventario)
    elif item.tipo == "prescricao":
        gravados = paginas_em_imagem(pdf, saida / item.tipo / pdf.stem, DPI_DA_PRESCRICAO)
    elif item.tipo == "laboratorio":
        texto = "\n".join(texto_das_paginas(pdf))
        gravados = [_gravar_laudo(texto, saida / item.tipo / f"{pdf.stem}.txt")]
        item.leitos = sorted({numero.zfill(2) for numero in LEITO_NO_LAUDO.findall(texto)})
        for numero in item.leitos:
            inventario.documentos_do_leito(numero).laboratorio = True
    item.saidas = [str(gravado.relative_to(saida)) for gravado in gravados]


def _imagens_dos_controles(pdf: Path, pasta: Path) -> list[Path]:
    """De cada folha, a página inteira (visão geral) e as metades de cima e de baixo."""
    imagens: list[Path] = []
    for n, inteira in enumerate(paginas_em_imagem(pdf, pasta, DPI_DA_FOLHA_INTEIRA), 1):
        imagens += [inteira, *metades_da_pagina_em_imagem(pdf, n, pasta, DPI_DAS_METADES)]
    return imagens


def _parear_folhas_de_controle(arquivo: str, paginas: int, inventario: Inventario) -> None:
    for primeira in range(1, paginas + 1, 2):
        par = list(range(primeira, min(primeira + 1, paginas) + 1))
        inventario.pares_de_controles.append(ParDeControles(arquivo=arquivo, paginas=par))
    if paginas % 2:
        inventario.avisos.append(
            f"{arquivo}: {paginas} páginas (ímpar) — o par sinais vitais + balanço de algum leito está incompleto"
        )


def _gravar_laudo(texto: str, destino: Path) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto, encoding="utf-8")
    return destino


def _juntar_evolucao(
    caminho: Path, item: ArquivoDoMaterial, evolucoes: dict[str, EvolucaoAnteriorDoLeito], inventario: Inventario
) -> None:
    """Soma os leitos do arquivo aos já lidos; leito repetido fica com o deste arquivo e vira aviso."""
    lidos, avisos = ler_evolucao_anterior(linhas_do_arquivo(caminho))
    inventario.avisos += [f"{item.arquivo}: {aviso}" for aviso in avisos]
    for numero in lidos:
        if numero in evolucoes:
            inventario.avisos.append(
                f"L{numero}: está em {_arquivo_do_leito(numero, inventario)} e em {item.arquivo}; "
                f"no {ARQUIVO_DA_EVOLUCAO} ficou o de {item.arquivo}"
            )
        inventario.documentos_do_leito(numero).evolucao_anterior = True
    evolucoes.update(lidos)
    item.leitos = sorted(lidos)
    item.saidas = [ARQUIVO_DA_EVOLUCAO]


def _arquivo_do_leito(numero: str, inventario: Inventario) -> str:
    """Último arquivo de evolução já lido que traz o leito."""
    return next(
        item.arquivo
        for item in reversed(inventario.arquivos)
        if ARQUIVO_DA_EVOLUCAO in item.saidas and numero in (item.leitos or [])
    )


def _avisos_do_que_falta(inventario: Inventario) -> list[str]:
    tipos = {item.tipo for item in inventario.arquivos}
    if any(_e_evolucao_em_texto(item) for item in inventario.arquivos):
        tipos.add("evolucao_anterior")
    esperados: dict[Tipo, str] = {
        "evolucao_anterior": "evolução anterior",
        "controles": "controles",
        "prescricao": "prescrição",
        "laboratorio": "laboratório",
    }
    avisos = [f"nenhum arquivo de {nome} na entrada" for tipo, nome in esperados.items() if tipo not in tipos]
    com_evolucao = [numero for numero, documentos in inventario.leitos.items() if documentos.evolucao_anterior]
    if "laboratorio" in tipos:
        sem_laudo = [numero for numero in com_evolucao if not inventario.leitos[numero].laboratorio]
        avisos += [f"L{numero}: sem laboratório do dia no laudo" for numero in sem_laudo]
    pares = len(inventario.pares_de_controles)
    if com_evolucao and pares and pares != len(com_evolucao):
        avisos.append(f"{pares} par(es) de folhas de controle para {len(com_evolucao)} leito(s) nas evoluções")
    return avisos


def _gravar_json(destino: Path, dados: dict) -> None:
    destino.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
