"""Word da nota de admissão: página, negrito, nome do arquivo, recusas, histórico e linha de comando."""

from pathlib import Path

import pytest
from docx import Document
from docx.shared import Pt
from docx.text.paragraph import Paragraph
from typer.testing import CliRunner

from plantao.admissao.word_da_admissao import NotaRecusada, conferir_admissao, gerar_word_da_admissao
from plantao.documentos.paginas_do_pdf import contar_paginas, texto_das_paginas
from plantao.linha_de_comando import app

NOTA = """98 - PACIENTE FICTÍCIO
ADMISSÃO UTI 2 - 01-01-26

Paciente de 70 anos, em 1º dia de internação em UTI por quadro de:
1. Choque séptico de foco urinário

Admissão (01/01/26): chegou do PS sonolento.

HPMA: febre e disúria há 3 dias.

ALERGIAS: nega

Dispositivos:
CVC - VJID (01/01)
SVD -

Sinais Vitais admissão:
FC: 112 bpm
Temp:

Exames Complementares:
- Urina I (01/01): leucocitúria.
   => Demais achados: nitrito positivo.

Plano terapêutico e Condutas:
1. Infeccioso:
- Mantida ceftriaxona: 2 g EV 1x/dia.
2. Hemodinâmico: noradrenalina para PAM >= 65 mmHg.
3. Fisioterapia motora.
"""
NOME = "01-01-26-uti2-admissao-leito98.docx"


def _negrito(paragrafo: Paragraph) -> str:
    return "".join(trecho.text for trecho in paragrafo.runs if trecho.bold or trecho.style.font.bold)


def _paragrafos(docx: Path) -> list[Paragraph]:
    return Document(str(docx)).paragraphs


def test_a4_com_as_margens_da_admissao(tmp_path: Path):
    secao = Document(str(gerar_word_da_admissao(NOTA, tmp_path))).sections[0]
    assert (round(secao.page_width.cm, 2), round(secao.page_height.cm, 2)) == (21.0, 29.7)
    assert (round(secao.left_margin.cm, 2), round(secao.right_margin.cm, 2)) == (1.25, 1.34)
    assert (round(secao.top_margin.cm, 2), round(secao.bottom_margin.cm, 2)) == (2.5, 2.5)


def test_cada_linha_da_nota_vira_um_paragrafo(tmp_path: Path):
    gerado = gerar_word_da_admissao(NOTA, tmp_path)
    assert [paragrafo.text for paragrafo in _paragrafos(gerado)] == NOTA.rstrip().split("\n")


def test_negrito_so_nos_titulos_e_rotulos(tmp_path: Path):
    negritos = [negrito for p in _paragrafos(gerar_word_da_admissao(NOTA, tmp_path)) if (negrito := _negrito(p))]
    assert negritos == [
        "98 - PACIENTE FICTÍCIO",
        "ADMISSÃO UTI 2 - 01-01-26",
        "Paciente de 70 anos, em 1º dia de internação em UTI por quadro de:",
        "Admissão (01/01/26):",
        "HPMA:",
        "ALERGIAS:",
        "Dispositivos:",
        "Sinais Vitais admissão:",
        "FC:",
        "Temp:",
        "Exames Complementares:",
        "- Urina I (01/01):",
        "Plano terapêutico e Condutas:",
        "1. Infeccioso:",
        "2. Hemodinâmico:",
        "3. Fisioterapia motora.",
    ]


@pytest.mark.parametrize(
    ("cabecalho", "nome"),
    [
        ("98 - FULANO\nADMISSÃO UTI 2 - 01-01-26", NOME),
        ("3 – FULANO\n\nADMISSÃO UTI 1 – 05-02-2026", "05-02-26-uti1-admissao-leito03.docx"),
        ("03 - FULANO\nADMISSÃO UTI 2 - 01/01/26 NOTURNO", "01-01-26-uti2-admissao-leito03.docx"),
    ],
)
def test_nome_do_arquivo_sai_do_cabecalho(tmp_path: Path, cabecalho: str, nome: str):
    assert gerar_word_da_admissao(cabecalho, tmp_path / "saida") == tmp_path / "saida" / nome


@pytest.mark.parametrize("nota", ["", "FULANO\nADMISSÃO UTI 2 - 01-01-26", "98 - FULANO\nADMISSÃO UTI 2"])
def test_cabecalho_fora_do_modelo_e_recusado(tmp_path: Path, nota: str):
    with pytest.raises(NotaRecusada, match="cabeçalho fora do modelo"):
        gerar_word_da_admissao(nota, tmp_path)


@pytest.mark.parametrize("marca", ["? bpm", "...", "…", "[ ]", "não informado"])
def test_campo_sem_dado_preenchido_e_recusado_sem_gravar(tmp_path: Path, marca: str):
    with pytest.raises(NotaRecusada, match="campo sem dado fica só com o rótulo: FC"):
        gerar_word_da_admissao(NOTA.replace("112 bpm", marca), tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_refazer_guarda_todas_as_versoes_anteriores(tmp_path: Path):
    for fc in ("101 bpm", "102 bpm", "103 bpm"):
        gerado = gerar_word_da_admissao(NOTA.replace("112 bpm", fc), tmp_path)
        gerado.with_suffix(".pdf").write_text(fc)
    versoes = [*sorted(tmp_path.glob(f"historico/*/{NOME}")), gerado]
    assert [next(p.text for p in _paragrafos(v) if p.text.startswith("FC")) for v in versoes] == [
        "FC: 101 bpm",
        "FC: 102 bpm",
        "FC: 103 bpm",
    ]
    assert [versao.with_suffix(".pdf").read_text() for versao in versoes] == ["101 bpm", "102 bpm", "103 bpm"]


def test_nota_recusada_nao_tira_do_lugar_a_versao_anterior(tmp_path: Path):
    gerado = gerar_word_da_admissao(NOTA, tmp_path)
    with pytest.raises(NotaRecusada):
        gerar_word_da_admissao(NOTA.replace("112", "?"), tmp_path)
    assert list(tmp_path.iterdir()) == [gerado]


def test_admissao_limpa_passa_na_conferencia_em_uma_folha(tmp_path: Path):
    gerado = gerar_word_da_admissao(NOTA, tmp_path)
    assert conferir_admissao(gerado) == []
    assert contar_paginas(gerado.with_suffix(".pdf")) == 1


def test_plano_que_nao_cabe_na_primeira_folha_vai_inteiro_para_a_segunda(tmp_path: Path):
    historia = "\n".join(f"dia {n}" for n in range(35))
    gerado = gerar_word_da_admissao(NOTA.replace("febre e disúria há 3 dias.", historia), tmp_path)
    assert conferir_admissao(gerado) == []
    primeira, segunda = texto_das_paginas(gerado.with_suffix(".pdf"))
    assert "Plano terapêutico" not in primeira
    assert segunda.startswith("Plano terapêutico")


def test_conferencia_pega_o_que_foi_editado_no_word(tmp_path: Path):
    gerado = gerar_word_da_admissao(NOTA, tmp_path)
    documento = Document(str(gerado))
    documento.add_paragraph("FR: ? ipm").runs[0].font.size = Pt(12)
    documento.save(str(gerado))
    erros = conferir_admissao(gerado)
    assert any("12 pt" in erro for erro in erros)
    assert any("campo sem dado fica só com o rótulo: FR: ? ipm" in erro for erro in erros)


def test_conferencia_sem_libreoffice_reprova(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    gerado = gerar_word_da_admissao(NOTA, tmp_path)
    monkeypatch.setenv("PATH", "")
    (erro,) = conferir_admissao(gerado)
    assert "sem PDF" in erro


@pytest.mark.parametrize(
    ("nota", "saida", "na_tela"),
    [
        (NOTA, 0, "1 página(s)"),
        (NOTA.replace("112", "?"), 2, "campo sem dado"),
        (NOTA.replace("112", "(revisar)"), 4, "(revisar)"),
    ],
)
def test_codigo_de_saida_do_comando(tmp_path: Path, nota: str, saida: int, na_tela: str):
    arquivo = tmp_path / "nota.txt"
    arquivo.write_text(nota, encoding="utf-8")
    resultado = CliRunner().invoke(app, ["admissao", str(arquivo), str(tmp_path / "saida")])
    assert resultado.exit_code == saida, resultado.output
    assert na_tela in resultado.output


def test_nota_que_nao_esta_em_utf_8_sai_2_sem_gravar(tmp_path: Path):
    arquivo = tmp_path / "nota.txt"
    arquivo.write_bytes(NOTA.encode("cp1252", errors="replace"))
    resultado = CliRunner().invoke(app, ["admissao", str(arquivo), str(tmp_path / "saida")])
    assert (resultado.exit_code, resultado.output) == (2, "nota.txt não está em UTF-8: salve de novo em UTF-8\n")
    assert not (tmp_path / "saida").exists()
