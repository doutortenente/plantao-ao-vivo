"""Páginas de um PDF: contar, ler o texto e virar imagem. As páginas contam a partir de 1."""

import re
from pathlib import Path
from typing import Literal

import pypdfium2 as pdfium  # type: ignore[import-untyped]
from PIL import Image

PONTOS_POR_POLEGADA = 72
SOBREPOSICAO_EM_POLEGADAS = 0.2  # 60 pixels a 300 dpi: a linha manuscrita do meio da folha sai inteira nas duas metades
QUALIDADE_DO_JPG = 72


def contar_paginas(pdf: Path) -> int:
    with pdfium.PdfDocument(pdf) as documento:
        return len(documento)


def texto_das_paginas(pdf: Path) -> list[str]:
    with pdfium.PdfDocument(pdf) as documento:
        return [_texto(pagina) for pagina in documento]


def pagina_tem_texto(pdf: Path, n: int, minimo: int = 20) -> bool:
    """A página `n` tem mais de `minimo` caracteres; a escaneada não tem."""
    with pdfium.PdfDocument(pdf) as documento:
        return len(_texto(_pagina(documento, n)).strip()) > minimo


def paginas_em_imagem(
    pdf: Path, pasta: Path, dpi: int = 150, formato: Literal["png", "jpg"] = "png", cinza: bool = False
) -> list[Path]:
    """Uma imagem por página, "<pdf>-1.png", com zero à esquerda a partir de 10 páginas.

    As imagens da versão anterior do mesmo PDF são apagadas.
    """
    pasta.mkdir(parents=True, exist_ok=True)
    nome_de_pagina = re.compile(rf"{re.escape(pdf.stem)}-\d+\.{formato}")
    for antiga in [arquivo for arquivo in pasta.iterdir() if nome_de_pagina.fullmatch(arquivo.name)]:
        antiga.unlink()
    imagens = []
    with pdfium.PdfDocument(pdf) as documento:
        algarismos = len(str(len(documento)))
        for n, pagina in enumerate(documento, 1):
            destino = pasta / f"{pdf.stem}-{n:0{algarismos}d}.{formato}"
            _desenhar(pagina, dpi, cinza).save(destino, dpi=(dpi, dpi), quality=QUALIDADE_DO_JPG)
            imagens.append(destino)
    return imagens


def metades_da_pagina_em_imagem(pdf: Path, n: int, pasta: Path, dpi: int = 300) -> tuple[Path, Path]:
    """Metade de cima e metade de baixo da página `n`, cada uma passando um pouco do meio."""
    pasta.mkdir(parents=True, exist_ok=True)
    with pdfium.PdfDocument(pdf) as documento:
        folha = _desenhar(_pagina(documento, n), dpi)
    meio, sobra = folha.height // 2, round(SOBREPOSICAO_EM_POLEGADAS * dpi)
    cima, baixo = pasta / f"{pdf.stem}-{n}-cima.png", pasta / f"{pdf.stem}-{n}-baixo.png"
    folha.crop((0, 0, folha.width, meio + sobra)).save(cima, dpi=(dpi, dpi))
    folha.crop((0, meio - sobra, folha.width, folha.height)).save(baixo, dpi=(dpi, dpi))
    return cima, baixo


def _pagina(documento: pdfium.PdfDocument, n: int) -> pdfium.PdfPage:
    if not 1 <= n <= len(documento):
        raise ValueError(f"página {n} não existe: o PDF tem {len(documento)} página(s)")
    return documento[n - 1]


def _texto(pagina: pdfium.PdfPage) -> str:
    return pagina.get_textpage().get_text_range().replace("\r\n", "\n")


def _desenhar(pagina: pdfium.PdfPage, dpi: int, cinza: bool = False) -> Image.Image:
    return pagina.render(scale=dpi / PONTOS_POR_POLEGADA, grayscale=cinza).to_pil()
