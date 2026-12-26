"""Conferência dos Word prontos: fonte, tamanho, cor, texto proibido e uma folha por leito."""

import os
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from docx import Document
from docx.document import Document as Documento
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from plantao.documentos.conferir_documentos import conferir_entrega, conferir_word
from plantao.documentos.formato_do_papel import CINZA_DA_FAIXA_DE_TITULO, FONTE


def _documento(fonte: str | None = FONTE, tamanho: float | None = 10) -> Documento:
    """Documento em que tudo é herdado do estilo Normal."""
    documento = Document()
    documento.styles["Normal"].font.name = fonte
    documento.styles["Normal"].font.size = Pt(tamanho) if tamanho else None
    return documento


def _estilo(documento: Documento, nome: str, tipo: WD_STYLE_TYPE = WD_STYLE_TYPE.PARAGRAPH):
    """Estilo novo; o de parágrafo herda do Normal, como os que o Word cria."""
    estilo = documento.styles.add_style(nome, tipo)
    if tipo == WD_STYLE_TYPE.PARAGRAPH:
        estilo.base_style = documento.styles["Normal"]
    return estilo


def _erros(documento: Documento, tmp_path: Path, *, evolucao: bool = True) -> list[str]:
    caminho = tmp_path / "x.docx"
    documento.save(str(caminho))
    return conferir_word(caminho, evolucao=evolucao)


def _word(caminho: Path, *linhas: str) -> Path:
    documento = _documento()
    for linha in linhas:
        documento.add_paragraph(linha)
    documento.save(str(caminho))
    return caminho


def _pdf(caminho: Path, paginas: int) -> Path:
    with pdfium.PdfDocument.new() as pdf:
        for _ in range(paginas):
            pdf.new_page(100, 100)
        pdf.save(caminho)
    return caminho


def _pintar_fundo(paragrafo_ou_estilo, cor: str) -> None:
    fundo = OxmlElement("w:shd")
    for atributo, valor in (("val", "clear"), ("color", "auto"), ("fill", cor)):
        fundo.set(qn(f"w:{atributo}"), valor)
    paragrafo_ou_estilo._element.get_or_add_pPr().append(fundo)


def test_documento_limpo_passa(tmp_path):
    documento = _documento()
    documento.add_paragraph("PAS: 132 - 88 mmHg [1x < 90]")
    documento.add_paragraph("– RX tórax")
    assert _erros(documento, tmp_path) == []


@pytest.mark.parametrize("parte", ["header", "footer", "first_page_header", "even_page_footer"])
def test_cabecalho_e_rodape_tambem_sao_conferidos(tmp_path, parte):
    documento = _documento()
    documento.add_paragraph("PAS: 132 - 88 mmHg")
    paragrafo = getattr(documento.sections[0], parte).paragraphs[0]
    trecho = paragrafo.add_run("UTI 2 (revisar)")
    trecho.font.name, trecho.font.size, trecho.font.color.rgb = "Arial", Pt(14), RGBColor(255, 0, 0)
    _pintar_fundo(paragrafo, "FFFF00")
    achados = "\n".join(_erros(documento, tmp_path))
    for erro in ("fonte fora do padrão: Arial", "14 pt", "1 trecho(s) com cor", "1 fundo(s)", '"(revisar)" no texto'):
        assert erro in achados


def test_estilo_usado_so_no_rodape_tambem_e_conferido(tmp_path):
    documento = _documento()
    _pintar_fundo(_estilo(documento, "Faixa"), "FFFF00")
    documento.sections[0].footer.paragraphs[0].style = documento.styles["Faixa"]
    (achado,) = _erros(documento, tmp_path)
    assert "fundo(s) ou fio(s) com cor" in achado


def test_cabecalho_e_rodape_no_padrao_passam(tmp_path):
    documento = _documento()
    documento.sections[0].header.paragraphs[0].text = "UTI 2"
    documento.sections[0].footer.paragraphs[0].text = "01/01/2026"
    assert _erros(documento, tmp_path) == []


@pytest.mark.parametrize(
    ("linha", "erro"),
    [
        ("PAS: 132 (Revisar) - 88", "(revisar)"),
        ("FC: 112 – 88 bpm", "travessão"),
        ("FC: 112—88 bpm", "travessão"),
        ("1. IRA ↑ CR 1,7", "seta"),
        ("Sup O2: CNAF FiO2 40 % (FiO2 das 07 h rasurada)", "nota de leitura"),
        ("PAD: 75 - 61 mmHg (17 h ilegível)", "nota de leitura"),
        ("Evacuação: não registrada", "nota de leitura"),
    ],
)
def test_texto_proibido_na_evolucao(tmp_path, linha, erro):
    documento = _documento()
    documento.add_paragraph(linha)
    (achado,) = _erros(documento, tmp_path)
    assert erro in achado


def test_seta_e_nota_de_leitura_so_sao_proibidas_na_evolucao(tmp_path):
    documento = _documento()
    documento.add_paragraph("CR ↑, folha das 17 h ilegível")
    assert _erros(documento, tmp_path, evolucao=False) == []


def test_texto_proibido_partido_em_dois_trechos(tmp_path):
    documento = _documento()
    paragrafo = documento.add_paragraph("FC: 112 ")
    paragrafo.add_run("– 88 bpm").bold = True
    assert "travessão" in _erros(documento, tmp_path)[0]


def test_fonte_tamanho_e_cor_postos_no_trecho(tmp_path):
    documento = _documento()
    fonte = documento.add_paragraph().add_run("K 3,3").font
    fonte.name, fonte.size, fonte.color.rgb = "Arial", Pt(12), RGBColor(0xC0, 0, 0)
    erros = "\n".join(_erros(documento, tmp_path))
    assert "Arial" in erros
    assert "12 pt" in erros
    assert "trecho(s) com cor" in erros


def test_letra_acentuada_em_outra_fonte(tmp_path):
    """O Word desenha "ã" e "ç" com a fonte hAnsi, não com a ascii."""
    documento = _documento()
    trecho = documento.add_paragraph().add_run("não")
    trecho.font.name = FONTE
    trecho._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
    assert "Calibri" in "\n".join(_erros(documento, tmp_path))


@pytest.mark.parametrize("tamanho", [8, 8.5, 9, 9.5, 10, 13, 20])
def test_tamanhos_aprovados_na_ficha(tmp_path, tamanho):
    documento = _documento()
    documento.add_paragraph().add_run("LEITO").font.size = Pt(tamanho)
    assert _erros(documento, tmp_path, evolucao=False) == []


@pytest.mark.parametrize(("tamanho", "evolucao"), [(11, False), (10.5, False), (13, True), (9, True)])
def test_tamanhos_recusados(tmp_path, tamanho, evolucao):
    documento = _documento()
    documento.add_paragraph().add_run("LEITO").font.size = Pt(tamanho)
    assert f"{tamanho:g} pt" in "\n".join(_erros(documento, tmp_path, evolucao=evolucao))


def test_trecho_sem_texto_nao_conta_tamanho(tmp_path):
    documento = _documento()
    documento.add_paragraph().add_run().font.size = Pt(48)
    assert _erros(documento, tmp_path) == []


def test_herda_do_estilo_do_paragrafo_e_do_estilo_base(tmp_path):
    documento = _documento()
    base = _estilo(documento, "Base")
    base.font.name, base.font.size = "Arial", Pt(12)
    filho = _estilo(documento, "Filho")
    filho.base_style = base
    documento.add_paragraph("K 3,3", style="Filho")
    erros = "\n".join(_erros(documento, tmp_path))
    assert "Arial" in erros
    assert "12 pt" in erros


def test_estilo_do_trecho_vence_o_do_paragrafo(tmp_path):
    documento = _documento()
    _estilo(documento, "Grande").font.size = Pt(12)
    _estilo(documento, "Corpo", WD_STYLE_TYPE.CHARACTER).font.size = Pt(10)
    documento.add_paragraph(style="Grande").add_run("K 3,3", style="Corpo")
    assert _erros(documento, tmp_path) == []


def test_estilo_sem_uso_nao_e_julgado(tmp_path):
    documento = _documento()
    _estilo(documento, "Sem Uso").font.name = "Arial"
    documento.add_paragraph("K 3,3")
    assert _erros(documento, tmp_path) == []


def test_sem_fonte_nem_tamanho_nos_estilos_vale_o_padrao_do_documento(tmp_path):
    """O modelo do python-docx traz fonte do tema e 11 pt no docDefaults."""
    documento = _documento(fonte=None, tamanho=None)
    documento.add_paragraph("K 3,3")
    erros = "\n".join(_erros(documento, tmp_path))
    assert "tema" in erros
    assert "11 pt" in erros


def test_estilo_sem_base_nao_herda_do_normal(tmp_path):
    documento = _documento()
    documento.styles.add_style("Solto", WD_STYLE_TYPE.PARAGRAPH)
    documento.add_paragraph("K 3,3", style="Solto")
    assert "11 pt" in "\n".join(_erros(documento, tmp_path))


def test_normal_fora_da_fonte_e_erro_mesmo_sem_texto_nele(tmp_path):
    documento = _documento(fonte="Arial")
    documento.add_paragraph().add_run("K 3,3").font.name = FONTE
    assert _erros(documento, tmp_path) == ["x.docx: estilo Normal em Arial, não Times New Roman"]


def test_cor_herdada_do_estilo_e_erro_e_preto_passa(tmp_path):
    documento = _documento()
    _estilo(documento, "Alerta").font.color.rgb = RGBColor(0xC0, 0, 0)
    _estilo(documento, "Preto").font.color.rgb = RGBColor(0, 0, 0)
    documento.add_paragraph("K 3,3", style="Preto")
    assert _erros(documento, tmp_path) == []
    documento.add_paragraph("K 3,3", style="Alerta")
    assert _erros(documento, tmp_path) == ["x.docx: 1 trecho(s) com cor (destaque é só negrito)"]


def test_texto_cinza_e_erro(tmp_path):
    documento = _documento()
    documento.add_paragraph().add_run("K 3,3").font.color.rgb = RGBColor(0x80, 0x80, 0x80)
    assert "trecho(s) com cor" in "\n".join(_erros(documento, tmp_path))


@pytest.mark.parametrize(("cor", "passa"), [(CINZA_DA_FAIXA_DE_TITULO, True), ("FFFFFF", True), ("FFFF00", False)])
@pytest.mark.parametrize("no_estilo", [False, True])
def test_fundo_so_cinza_preto_ou_branco(tmp_path, cor, passa, no_estilo):
    documento = _documento()
    estilo = _estilo(documento, "Faixa")
    paragrafo = documento.add_paragraph("PRESCRIÇÃO", style="Faixa")
    _pintar_fundo(estilo if no_estilo else paragrafo, cor)
    assert any("fundo" in erro for erro in _erros(documento, tmp_path, evolucao=False)) is not passa


def test_estilo_de_tabela_colorido_e_erro(tmp_path):
    documento = _documento()
    documento.add_table(1, 1, style="Light Grid Accent 1").cell(0, 0).text = "K 3,3"
    assert any("fio" in erro for erro in _erros(documento, tmp_path, evolucao=False))


def test_marca_texto_e_erro(tmp_path):
    documento = _documento()
    documento.add_paragraph().add_run("K 3,3").font.highlight_color = WD_COLOR_INDEX.YELLOW
    assert any("fundo" in erro for erro in _erros(documento, tmp_path))


def test_entrega_com_uma_folha_por_leito_passa(tmp_path):
    evolucoes, ficha = _word(tmp_path / "evo.docx", "FC: 112 - 88"), _word(tmp_path / "ficha.docx", "LEITO 04 → TC")
    erros, avisos = conferir_entrega(evolucoes, ficha, _pdf(tmp_path / "ficha.pdf", 2), 2)
    assert erros == []
    assert avisos == ["ficha.docx: seta → no texto: LEITO 04 → TC"]


def test_entrega_com_folha_a_mais_e_erro(tmp_path):
    evolucoes, ficha = _word(tmp_path / "evo.docx", "FC: 112 - 88"), _word(tmp_path / "ficha.docx", "LEITO")
    erros, _ = conferir_entrega(evolucoes, ficha, _pdf(tmp_path / "ficha.pdf", 2), 1)
    assert erros == ["ficha-cola com 2 página(s) para 1 leito(s): tem de ser 1 folha por leito"]


def test_entrega_confere_cada_word_com_as_regras_dele(tmp_path):
    evolucoes, ficha = _word(tmp_path / "evo.docx", "CR ↑"), _word(tmp_path / "ficha.docx", "CR ↑")
    erros, _ = conferir_entrega(evolucoes, ficha, _pdf(tmp_path / "ficha.pdf", 1), 1)
    assert erros == ["evo.docx: seta ↑/↓ no texto: CR ↑"]


def test_entrega_sem_o_pdf_da_ficha_e_erro(tmp_path):
    evolucoes, ficha = _word(tmp_path / "evo.docx", "x"), _word(tmp_path / "ficha.docx", "x")
    erros, _ = conferir_entrega(evolucoes, ficha, tmp_path / "ficha.pdf", 1)
    assert "ficha.pdf não existe" in erros[0]


def test_pdf_mais_velho_que_a_ficha_nao_vale(tmp_path):
    pdf = _pdf(tmp_path / "ficha.pdf", 1)
    evolucoes, ficha = _word(tmp_path / "evo.docx", "x"), _word(tmp_path / "ficha.docx", "x")
    uma_hora_antes = ficha.stat().st_mtime - 3600
    os.utime(pdf, (uma_hora_antes, uma_hora_antes))
    erros, _ = conferir_entrega(evolucoes, ficha, pdf, 1)
    assert "ficha.pdf é de uma versão anterior" in erros[0]
