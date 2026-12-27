"""Transforma páginas de PDF, inteiras ou um recorte, em PNG."""
from pathlib import Path

import pymupdf


def gravar_paginas(pdf: Path, destino: Path, dpi: int = 150, paginas: list[int] | None = None,
                   recorte: tuple[float, float, float, float] | None = None) -> list[Path]:
    """`paginas` conta de 1; `recorte` é (x0, y0, x1, y1) em pontos (1/72 de polegada), do canto de cima à esquerda."""
    destino.mkdir(parents=True, exist_ok=True)
    parte = "-recorte-" + "-".join(f"{medida:g}" for medida in recorte) if recorte else ""
    imagens = []
    with pymupdf.open(pdf) as documento:
        for numero in paginas or range(1, documento.page_count + 1):
            imagem = destino / f"{pdf.stem}-p{numero:02d}-{dpi}dpi{parte}.png"
            documento[numero - 1].get_pixmap(dpi=dpi, clip=recorte).save(imagem)
            imagens.append(imagem)
    return imagens
