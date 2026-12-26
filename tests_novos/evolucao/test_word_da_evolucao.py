"""Word da evolução: um estilo do modelo por parágrafo, rótulos e flags em negrito, um leito por página."""

from pathlib import Path

import pytest
from clinica.leito_minimo import leito_minimo, meta_minima
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Cm, Pt

from plantao.contrato_do_plantao import Plantao
from plantao.documentos.conferir_documentos import conferir_word
from plantao.evolucao.word_da_evolucao import (
    MODELO_DA_EVOLUCAO,
    EstiloDoParagrafo,
    EstiloDoTrecho,
    gerar_word_da_evolucao,
    nome_do_arquivo,
)

LEITO_COMPLETO = {
    "vitais": {"PAM": [81, 60, 62], "SpO2": [98, 90]},
    "perdas": [{"nome": "diurese (SVD)", "ml": 1200}],
    "peso_kg": 70,
    "laboratorio": ["Gaso (05/12 00:34): pH 7,31 / Lactato 3,1", "HB: 9,7 g/dl | HT: 28 %"],
    "exame_fisico": ["- ACV: RCR em 2T.", "Vigil e orientado."],
    "evolucao": ["Queda da PAM às 03 h: noradrenalina reiniciada [2x < 65]."],
    "impressao": ["Choque séptico: em melhora", "2. LRA [KDIGO 2 pelo débito]"],
    "conduta": ["1. Renal: diurético; peso diário.", "2. Infeccioso: mantido Tazocin.", "Alta amanhã."],
}


def gerar(tmp_path: Path, *leitos, **meta):
    plantao = Plantao(meta=meta_minima(**meta), leitos=list(leitos))
    return Document(str(gerar_word_da_evolucao(plantao, tmp_path / "evolucao.docx")))


def paragrafo(documento, comeco: str):
    return next(p for p in documento.paragraphs if p.text.startswith(comeco))


def em_destaque(paragrafo) -> list[str]:
    return [trecho.text for trecho in paragrafo.runs if trecho.style.name in ("Rótulo", "Flag")]


@pytest.fixture
def completo(tmp_path: Path):
    return gerar(tmp_path, leito_minimo(**LEITO_COMPLETO))


# ── nome do arquivo ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("meta", "classe", "extensao", "nome"),
    [
        ({"turno": "diurno"}, "evolucoes", "docx", "01-01-26-uti2-evolucoes-diurno.docx"),
        ({"turno": " Noturno "}, "ficha-cola", "pdf", "01-01-26-uti2-ficha-cola-noturno.pdf"),
        ({"turno": "diurno estendido"}, "evolucoes", "docx", "01-01-26-uti2-evolucoes-diurno-estendido.docx"),
        ({"turno": " "}, "evolucoes", "docx", "01-01-26-uti2-evolucoes.docx"),
    ],
)
def test_nome_do_arquivo_tem_data_unidade_classe_e_turno(meta, classe, extensao, nome):
    assert nome_do_arquivo(meta_minima(**meta), classe, extensao) == nome


# ── cabeçalho e páginas ──────────────────────────────────────────────────────


def test_cabecalho_do_leito(completo):
    titulo, subtitulo = completo.paragraphs[:2]
    assert (titulo.text, titulo.style.name) == ("LEITO 99  Paciente", "Leito título")
    assert subtitulo.text == "60M  ·  D2 UTI  ·  Evolução noturna UTI 2  ·  01/01/2026"
    assert subtitulo.style.name == "Leito subtítulo"


def test_turno_fora_do_padrao_sai_como_foi_escrito(tmp_path):
    documento = gerar(tmp_path, leito_minimo(), turno="extra")
    assert "Evolução extra UTI 2" in documento.paragraphs[1].text


def test_cada_leito_comeca_numa_pagina_nova(tmp_path):
    documento = gerar(tmp_path, leito_minimo(leito="01"), leito_minimo(leito="02"))
    titulos = [p for p in documento.paragraphs if p.text.startswith("LEITO")]
    assert [p.text[:8] for p in titulos] == ["LEITO 01", "LEITO 02"]
    assert all(p.style.paragraph_format.page_break_before for p in titulos)


# ── seções ───────────────────────────────────────────────────────────────────


def test_vitais_e_balanco_tem_um_paragrafo_por_item_e_debito_na_linha_da_diurese(completo):
    textos = [p.text for p in completo.paragraphs]
    inicio = next(i for i, texto in enumerate(textos) if texto.startswith("Sinais vitais + balanço"))
    assert [texto.split(":")[0] for texto in textos[inicio + 1 : inicio + 4]] == ["PAM", "SpO2", "Peso"]
    assert em_destaque(paragrafo(completo, "Diurese")) == ["Diurese:", "Débito urinário:"]


def test_flag_do_vital_sai_em_negrito(completo):
    assert em_destaque(paragrafo(completo, "PAM")) == ["PAM:", "[2x < 65]"]


def test_rotulo_da_gaso_em_negrito_ate_a_hora_da_coleta(completo):
    assert em_destaque(paragrafo(completo, "Gaso")) == ["Gaso (05/12 00:34):"]


def test_fora_dos_vitais_so_o_primeiro_rotulo_da_linha_sai_em_negrito(completo):
    assert em_destaque(paragrafo(completo, "HB")) == ["HB:"]


def test_exame_fisico_com_marcador_tem_recuo_e_rotulo_em_negrito(completo):
    achado = paragrafo(completo, "- ACV")
    assert (achado.style.name, em_destaque(achado)) == ("Linha com marcador", ["- ACV:"])
    sem_rotulo = paragrafo(completo, "Vigil")
    assert (sem_rotulo.style.name, em_destaque(sem_rotulo)) == ("Linha", [])


def test_nos_eventos_so_a_flag_sai_em_negrito(completo):
    assert em_destaque(paragrafo(completo, "Queda da PAM")) == ["[2x < 65]"]


def test_na_impressao_so_o_numero_sai_em_negrito(completo):
    for comeco, numero in (("1. Choque", "1. "), ("2. LRA", "2. ")):
        problema = paragrafo(completo, comeco)
        assert (problema.style.name, em_destaque(problema)) == ("Linha com marcador", [numero])


def test_no_plano_o_tema_sai_em_negrito_e_as_ordens_com_recuo_proprio(completo):
    assert em_destaque(paragrafo(completo, "1. Renal")) == ["1. Renal:"]
    assert em_destaque(paragrafo(completo, "2. Infeccioso")) == ["2. Infeccioso:"]
    ordem = paragrafo(completo, "- Diurético")
    assert (ordem.style.name, em_destaque(ordem)) == ("Linha do plano", [])
    assert paragrafo(completo, "Alta").style.name == "Linha"


def test_secao_sem_conteudo_sai_so_com_o_titulo(tmp_path):
    documento = gerar(tmp_path, leito_minimo(impressao=["SARA."]))
    textos = [p.text for p in documento.paragraphs]
    eventos = textos.index("Evolução / Eventos 24 h:")
    assert textos[eventos + 1 : eventos + 3] == ["", "Impressão / Problemas ativos:"]
    assert documento.paragraphs[eventos + 1].style.name == "Seção vazia"


def test_linha_em_branco_no_meio_da_secao_nao_vira_paragrafo(tmp_path):
    documento = gerar(tmp_path, leito_minimo(evolucao=["Febre.", " ", "Hemocultura."]))
    textos = [p.text for p in documento.paragraphs]
    assert textos[textos.index("Febre.") + 1] == "Hemocultura."


# ── modelo ───────────────────────────────────────────────────────────────────


def test_o_modelo_tem_todos_os_estilos_que_o_codigo_usa():
    tipos = {estilo.name: estilo.type for estilo in Document(str(MODELO_DA_EVOLUCAO)).styles}
    assert {nome: tipos.get(nome) for nome in EstiloDoParagrafo} == dict.fromkeys(
        EstiloDoParagrafo, WD_STYLE_TYPE.PARAGRAPH
    )
    assert {nome: tipos.get(nome) for nome in EstiloDoTrecho} == dict.fromkeys(EstiloDoTrecho, WD_STYLE_TYPE.CHARACTER)


def test_o_modelo_esta_vazio_e_sem_autor():
    modelo = Document(str(MODELO_DA_EVOLUCAO))
    propriedades = modelo.core_properties
    assert not modelo.paragraphs and not modelo.tables
    assert not any([propriedades.author, propriedades.title, propriedades.comments, propriedades.last_modified_by])


def test_o_modelo_traz_folha_margens_e_letra():
    modelo = Document(str(MODELO_DA_EVOLUCAO))
    folha, letra = modelo.sections[0], modelo.styles["Normal"].font
    assert [round(medida.cm, 1) for medida in (folha.page_width, folha.page_height)] == [21.0, 29.7]
    margens = (folha.top_margin, folha.bottom_margin, folha.left_margin, folha.right_margin)
    assert [round(margem.cm, 1) for margem in margens] == [1.8, 1.8, 2.0, 2.0]
    assert (letra.name, letra.size) == ("Times New Roman", Pt(10))


def test_recuos_da_linha_com_marcador_e_da_linha_do_plano():
    estilos = Document(str(MODELO_DA_EVOLUCAO)).styles
    recuos = {
        nome: (estilos[nome].paragraph_format.left_indent, estilos[nome].paragraph_format.first_line_indent)
        for nome in ("Linha com marcador", "Linha do plano")
    }
    assert recuos["Linha com marcador"] == pytest.approx((Cm(0.5), Cm(-0.5)), abs=Pt(0.1))
    assert recuos["Linha do plano"] == pytest.approx((Cm(0.9), Cm(-0.4)), abs=Pt(0.1))


def test_o_word_gerado_passa_na_conferencia(tmp_path):
    plantao = Plantao(meta=meta_minima(), leitos=[leito_minimo(**LEITO_COMPLETO), leito_minimo()])
    assert conferir_word(gerar_word_da_evolucao(plantao, tmp_path / "evolucao.docx"), evolucao=True) == []
