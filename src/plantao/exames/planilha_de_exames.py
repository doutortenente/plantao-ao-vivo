"""Planilha `exames-internacao.xlsx`: aba Resumo e uma aba por leito, com uma coluna por coleta."""

import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from functools import cached_property
from math import ceil
from pathlib import Path
from typing import Any

import xlsxwriter  # type: ignore[import-untyped]
from xlsxwriter.format import Format  # type: ignore[import-untyped]
from xlsxwriter.worksheet import Worksheet  # type: ignore[import-untyped]

from plantao.exames.serie_de_72h import BRASILIA
from plantao.exames.tabela_da_internacao import (
    TIPO_DA_GASO,
    LinhaDaTabela,
    TabelaDaInternacao,
    Valor,
    hora_da_coleta,
    so_letras_e_numeros,
)

# grupo -> (cor da faixa, cor das linhas)
CORES_DO_GRUPO = {
    "HEMOGRAMA": ("#C2185B", "#FCE4EC"),
    "GASOMETRIA": ("#1565C0", "#E3F2FD"),
    "FUNÇÃO RENAL": ("#00695C", "#E0F2F1"),
    "ELETRÓLITOS": ("#2E7D32", "#E8F5E9"),
    "HEPATO": ("#F9A825", "#FFF8E1"),
    "COAGULAÇÃO": ("#6A1B9A", "#F3E5F5"),
    "INFLAMATÓRIOS": ("#D84315", "#FBE9E7"),
    "MARCADORES CARDÍACOS": ("#B71C1C", "#FFEBEE"),
    "OUTROS": ("#546E7A", "#ECEFF1"),
    "URINA TIPO I": ("#9E9D24", "#FFFDE7"),
}
COR_DA_GASO = {"A": "#B71C1C", "V": "#0D47A1"}
AZUL_DO_LEITO = "#1565C0"

BORDA = {"border": 1, "border_color": "#BDBDBD"}
FAIXA_DO_TITULO = {"bold": True, "font_size": 14, "font_color": "#FFFFFF", "bg_color": "#263238"}
SUBTITULO = {"italic": True, "font_size": 9, "font_color": "#555555"}
CABECALHO = {"bold": True, "font_color": "#FFFFFF", "bg_color": "#455A64"}
CABECALHO_DO_RESUMO = CABECALHO | BORDA | {"align": "center"}
CABECALHO_DAS_COLETAS = CABECALHO_DO_RESUMO | {"font_size": 10, "valign": "vcenter", "text_wrap": True}
CELULA_DO_RESUMO = BORDA | {"bg_color": "#FFFFFF", "align": "center"}
TITULO_DE_SECAO = {"bold": True, "font_size": 11}
TEXTO_LONGO = {"valign": "top", "text_wrap": True}

COLUNAS_DO_RESUMO = {
    "Leito": 7,
    "Paciente": 36,
    "DIH": 12,
    "Coletas": 9,
    "Primeira": 15,
    "Última": 15,
    "Culturas": 10,
    "Pendentes": 11,
}
LARGURA_DO_EXAME, LARGURA_DA_UNIDADE, LARGURA_DA_COLETA = 16, 8, 8.5
LINHA_DO_CABECALHO = 3  # a partir de zero, como no XlsxWriter
PRIMEIRA_COLETA = 2
COLUNAS_MINIMAS = 8  # para o título e as culturas de quem tem poucas coletas
COLUNA_DO_RESULTADO = 5  # nas culturas, o exame ocupa C:E e o resultado, de F em diante
ALTURA_DA_LINHA_PT = 15
MARGEM_DA_CELULA = 5 / 7  # o XlsxWriter soma esta margem à largura que recebe

JA_HA_RESULTADO = " (já há resultado desta coleta na tabela)"


def gerar_planilha_de_exames(painel: dict[str, Any], caminho: Path) -> list[str]:
    """Grava a planilha do painel de exames-laboratorio/ e devolve os exames do laudo que ela não mostra.

    Além do painel, aceita `plantao` ("UTI 2 · plantão noturno 19/12/2026", no título) e, no paciente, `nome_curto`
    (o nome da aba; sem ele, o primeiro nome).
    """
    referencia = datetime.fromisoformat(painel["referencia"]).astimezone(BRASILIA).date()
    leitos = sorted((LeitoDaPlanilha(p, referencia) for p in painel["pacientes"]), key=lambda leito: leito.numero)
    with xlsxwriter.Workbook(caminho) as livro:
        formatos = Formatos(livro)
        _escrever_resumo(livro.add_worksheet("Resumo"), formatos, painel, leitos)
        for leito in leitos:
            _AbaDoLeito(livro.add_worksheet(leito.nome_da_aba), formatos, leito).escrever()
    return list(dict.fromkeys(nome for leito in leitos for nome in leito.tabela.fora))


class LeitoDaPlanilha:
    """O que a planilha mostra de um paciente do painel."""

    def __init__(self, paciente: Mapping[str, Any], referencia: date) -> None:
        self.numero: str = paciente["leito"]
        self.nome: str = paciente["nome"]
        self.desde = date.fromisoformat(paciente["desde"])
        self.tabela = TabelaDaInternacao(paciente["exames"], referencia)
        self._referencia = referencia
        self._paciente = paciente

    @property
    def nome_da_aba(self) -> str:
        curto = self._paciente.get("nome_curto") or self.nome.split()[0].capitalize()
        return re.sub(r"[\[\]:*?/\\]", "", f"L{self.numero} {curto}")[:31]

    @cached_property
    def horas_de_coleta(self) -> list[datetime]:
        """Sem repetir a hora das duas gasometrias da mesma coleta."""
        return list(dict.fromkeys(coleta.quando for coleta in self.tabela.coletas))

    @cached_property
    def culturas(self) -> list[Mapping[str, Any]]:
        return sorted(self._paciente.get("culturas") or [], key=lambda c: (self._hora(c["coleta"]), c["exame"]))

    @cached_property
    def pendentes(self) -> list[str]:
        """Uma linha por coleta: "05/01 00:10: MAGNESIO, UREIA (x2)"."""
        pedidos = self._paciente.get("pendentes_da_internacao") or self._paciente.get("pendentes") or []
        por_coleta: dict[str, list[str]] = {}
        for pedido in sorted(pedidos, key=lambda pedido: self._hora(pedido["coleta"])):
            nomes = [nome.removesuffix(" - SANGUE") for nome in pedido["exames"]]
            por_coleta.setdefault(pedido["coleta"], []).extend(nomes)
        return [self._linha_de_pendentes(coleta, nomes) for coleta, nomes in por_coleta.items()]

    def _linha_de_pendentes(self, coleta: str, nomes: list[str]) -> str:
        exames = ", ".join(f"{nome} (x{vezes})" if vezes > 1 else nome for nome, vezes in Counter(nomes).items())
        ja_ha = all(self._ja_ha_resultado(nome, coleta) for nome in nomes)
        return f"{coleta}: {exames}{JA_HA_RESULTADO if ja_ha else ''}"

    def _ja_ha_resultado(self, pedido: str, coleta: str) -> bool:
        nome = so_letras_e_numeros(pedido)
        das_culturas = [so_letras_e_numeros(c["exame"]) for c in self.culturas if c["coleta"] == coleta]
        return self.tabela.tem_resultado(pedido, self._hora(coleta)) or any(
            exame.startswith(nome) or nome.startswith(exame) for exame in das_culturas
        )

    def _hora(self, coleta: str) -> datetime:
        return hora_da_coleta(coleta, self._referencia)


class Formatos:
    """Formatos do XlsxWriter, um por combinação de propriedades."""

    def __init__(self, livro: xlsxwriter.Workbook) -> None:
        self._livro = livro
        self._prontos: dict[tuple[tuple[str, Any], ...], Format] = {}

    def __call__(self, propriedades: Mapping[str, Any]) -> Format:
        chave = tuple(sorted(propriedades.items()))
        if chave not in self._prontos:
            self._prontos[chave] = self._livro.add_format(dict(propriedades))
        return self._prontos[chave]


def _escrever_resumo(
    aba: Worksheet, formatos: Formatos, painel: Mapping[str, Any], leitos: list[LeitoDaPlanilha]
) -> None:
    aba.hide_gridlines(2)
    aba.freeze_panes(LINHA_DO_CABECALHO + 1, 0)
    titulo = " · ".join(filter(None, ("EXAMES DA INTERNAÇÃO", painel.get("plantao"))))
    _pintar_faixa(aba, 0, len(COLUNAS_DO_RESUMO), titulo, formatos(FAIXA_DO_TITULO))
    consulta = datetime.fromisoformat(painel["gerado_em"])
    aba.write_string(
        1,
        0,
        f"Banco de Resultados, consulta de {consulta:%d/%m/%Y %H:%M} (UTC). Data e hora = coleta. "
        "Toda a internação atual (desde a DIH).",
        formatos(SUBTITULO),
    )
    for coluna, (rotulo, largura) in enumerate(COLUNAS_DO_RESUMO.items()):
        _definir_largura(aba, coluna, coluna, largura)
        aba.write_string(LINHA_DO_CABECALHO, coluna, rotulo, formatos(CABECALHO_DO_RESUMO))
    for linha, leito in enumerate(leitos, LINHA_DO_CABECALHO + 1):
        horas = leito.horas_de_coleta
        aba.write_string(
            linha, 0, leito.numero, formatos(CELULA_DO_RESUMO | {"bold": True, "font_color": AZUL_DO_LEITO})
        )
        aba.write_string(linha, 1, leito.nome, formatos(CELULA_DO_RESUMO | {"align": "left"}))
        aba.write_string(linha, 2, f"{leito.desde:%d/%m/%Y}", formatos(CELULA_DO_RESUMO))
        aba.write_number(linha, 3, len(horas), formatos(CELULA_DO_RESUMO))
        primeira_e_ultima = [f"{hora:%d/%m/%y %H:%M}" for hora in (horas[0], horas[-1])] if horas else [None, None]
        for coluna, hora in enumerate(primeira_e_ultima, 4):
            aba.write(linha, coluna, hora, formatos(CELULA_DO_RESUMO))
        aba.write_number(linha, 6, len(leito.culturas), formatos(CELULA_DO_RESUMO))
        aba.write_number(linha, 7, len(leito.pendentes), formatos(CELULA_DO_RESUMO))


def _definir_largura(aba: Worksheet, primeira: int, ultima: int, largura: float) -> None:
    aba.set_column(primeira, ultima, largura - MARGEM_DA_CELULA)


def _pintar_faixa(aba: Worksheet, linha: int, colunas: int, titulo: str, formato: Format) -> None:
    aba.write_string(linha, 0, titulo, formato)
    for coluna in range(1, colunas):
        aba.write_blank(linha, coluna, None, formato)


@dataclass
class _AbaDoLeito:
    aba: Worksheet
    formatos: Formatos
    leito: LeitoDaPlanilha

    def __post_init__(self) -> None:
        self.coletas = self.leito.tabela.coletas
        self.colunas_da_tabela = PRIMEIRA_COLETA + len(self.coletas)
        self.colunas = max(COLUNAS_MINIMAS, self.colunas_da_tabela)

    def escrever(self) -> None:
        self._preparar_pagina()
        self._escrever_cabecalho()
        linha = self._escrever_tabela(LINHA_DO_CABECALHO + 1)
        linha = self._escrever_culturas(linha + 1)
        self._escrever_pendentes(linha + 1)

    def _preparar_pagina(self) -> None:
        self.aba.hide_gridlines(2)
        self.aba.freeze_panes(LINHA_DO_CABECALHO + 1, PRIMEIRA_COLETA)
        self.aba.set_landscape()
        self.aba.fit_to_pages(1, 0)
        _definir_largura(self.aba, 0, 0, LARGURA_DO_EXAME)
        _definir_largura(self.aba, 1, 1, LARGURA_DA_UNIDADE)
        if self.coletas:
            _definir_largura(self.aba, PRIMEIRA_COLETA, self.colunas_da_tabela - 1, LARGURA_DA_COLETA)

    def _escrever_cabecalho(self) -> None:
        titulo = f"LEITO {self.leito.numero}  ·  {self.leito.nome}"
        _pintar_faixa(self.aba, 0, self.colunas, titulo, self.formatos(FAIXA_DO_TITULO))
        desde = f"{self.leito.desde:%d/%m/%Y}"
        self.aba.write_string(
            1,
            0,
            f"DIH (censo): {desde}  ·  busca desde {desde}  ·  {len(self.leito.horas_de_coleta)} coletas  ·  "
            "gaso: pO2 > 60 = arterial (A), ≤ 60 = venosa (V)",
            self.formatos(SUBTITULO),
        )
        self.aba.set_row(LINHA_DO_CABECALHO, 2 * ALTURA_DA_LINHA_PT)
        rotulos = ["Exame", "Unid.", *(f"{coleta.quando:%d/%m\n%H:%M}" for coleta in self.coletas)]
        for coluna, rotulo in enumerate(rotulos):
            self.aba.write_string(LINHA_DO_CABECALHO, coluna, rotulo, self.formatos(CABECALHO_DAS_COLETAS))

    def _escrever_tabela(self, linha: int) -> int:
        grupo = ""
        for exame in self.leito.tabela.linhas():
            cor_da_faixa, cor_das_linhas = CORES_DO_GRUPO[exame.grupo]
            if exame.grupo != grupo:
                grupo = exame.grupo
                faixa = {"bold": True, "font_size": 10, "font_color": "#FFFFFF", "bg_color": cor_da_faixa}
                _pintar_faixa(self.aba, linha, self.colunas_da_tabela, grupo, self.formatos(faixa))
                linha += 1
            self._escrever_exame(linha, exame, BORDA | {"bg_color": cor_das_linhas})
            linha += 1
        return linha

    def _escrever_exame(self, linha: int, exame: LinhaDaTabela, celula: Mapping[str, Any]) -> None:
        alinhamento = {"align": "left"} if exame == TIPO_DA_GASO else {}
        self.aba.write_string(linha, 0, exame.rotulo, self.formatos({**celula, "bold": True, **alinhamento}))
        unidade = self.formatos({**celula, "font_size": 9, "font_color": "#666666"})
        self.aba.write(linha, 1, self.leito.tabela.unidade(exame) or None, unidade)
        valores = self.leito.tabela.valores.get(exame, {})
        for coluna, coleta in enumerate(self.coletas, PRIMEIRA_COLETA):
            self._escrever_valor(linha, coluna, exame, valores.get(coleta), {**celula, "align": "center"})

    def _escrever_valor(
        self, linha: int, coluna: int, exame: LinhaDaTabela, valor: Valor | None, celula: dict[str, Any]
    ) -> None:
        if valor is None:
            self.aba.write_blank(linha, coluna, None, self.formatos(celula))
        elif isinstance(valor, Decimal):
            formato = "0.000" if exame.rotulo == "Densidade" else _formato_do_numero(valor)
            self.aba.write_number(linha, coluna, float(valor), self.formatos({**celula, "num_format": formato}))
        else:
            if exame == TIPO_DA_GASO:
                celula |= {"bold": True, "font_color": COR_DA_GASO[valor]}
            self.aba.write_string(linha, coluna, valor, self.formatos(celula))

    def _escrever_culturas(self, linha: int) -> int:
        self.aba.write_string(linha, 0, "CULTURAS", self.formatos(TITULO_DE_SECAO))
        linha += 1
        if not self.leito.culturas:
            self.aba.write_string(linha, 0, "sem registro")
            return linha + 1
        _pintar_faixa(self.aba, linha, self.colunas, "Coleta", self.formatos(CABECALHO))
        for coluna, rotulo in ((1, "Liberado"), (2, "Exame"), (COLUNA_DO_RESULTADO, "Resultado")):
            self.aba.write_string(linha, coluna, rotulo, self.formatos(CABECALHO))
        for cultura in self.leito.culturas:
            linha += 1
            self._escrever_cultura(linha, cultura)
        return linha + 1

    def _escrever_cultura(self, linha: int, cultura: Mapping[str, Any]) -> None:
        exame, resultado = cultura["exame"], cultura["resultado"]
        if exame.startswith("ANTIBIOGRAMA - "):
            exame, germe = exame.split(" - ", 1)
            resultado = f"{germe} | {resultado}"
        self.aba.write_string(linha, 0, cultura["coleta"])
        self.aba.write(linha, 1, cultura.get("liberado") or None)
        texto = self.formatos(TEXTO_LONGO)
        self.aba.merge_range(linha, 2, linha, COLUNA_DO_RESULTADO - 1, "", texto)
        self.aba.write_string(linha, 2, exame, texto)
        self.aba.merge_range(linha, COLUNA_DO_RESULTADO, linha, self.colunas - 1, "", texto)
        self.aba.write_string(linha, COLUNA_DO_RESULTADO, resultado, texto)
        linhas_de_texto = max(
            ceil(len(exame) / (3 * LARGURA_DA_COLETA)),
            ceil(len(resultado) / ((self.colunas - COLUNA_DO_RESULTADO) * LARGURA_DA_COLETA)),
        )
        self.aba.set_row(linha, linhas_de_texto * ALTURA_DA_LINHA_PT)

    def _escrever_pendentes(self, linha: int) -> None:
        self.aba.write_string(linha, 0, "PENDENTES NO SITE", self.formatos(TITULO_DE_SECAO))
        for posicao, texto in enumerate(self.leito.pendentes or ["nenhum"], 1):
            self.aba.write_string(linha + posicao, 0, texto)


def _formato_do_numero(valor: Decimal) -> str:
    casas = -int(valor.normalize().as_tuple().exponent)
    if casas > 0:
        return "0." + "0" * casas
    return "#,##0" if abs(valor) >= 1000 else "0"
