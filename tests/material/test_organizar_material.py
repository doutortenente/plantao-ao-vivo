"""Da pasta de entrada do plantão para imagens, texto e inventário."""

import json
import shutil
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from docx import Document
from PIL import Image
from typer.testing import CliRunner

from plantao.documentos.converter_para_pdf import converter_para_pdf
from plantao.linha_de_comando import app
from plantao.material.organizar_material import classificar_arquivo, organizar_material

TEXTOS_DE_PDF = {
    "scan-1": "PLANEJAMENTO ASSISTENCIAL",
    "scan-2": "PRESCRIÇÃO MÉDICA",
    "scan-3": "Paciente: FICTICIO   Leito: 5\nHemoglobina 10,1 g/dl",
    "scan-4": "HPMA: dor torácica. Creatinina 1,2 na chegada",
    "scan-5": "recado sem pista nenhuma",
    "labs 11.11.26 leito 05": "Paciente: FICTICIO CINCO   Leito: 5\nHemoglobina 10,1 g/dl",
    "labs 11.11.26 leito 06": "Paciente: FICTICIO SEIS   Leito: 06\nHemoglobina 12,2 g/dl",
}


@pytest.fixture(scope="module")
def pdfs(tmp_path_factory) -> dict[str, Path]:
    """Um PDF de uma página para cada texto, feitos numa conversão só."""
    pasta = tmp_path_factory.mktemp("pdfs")
    for nome, texto in TEXTOS_DE_PDF.items():
        _word(pasta / f"{nome}.docx", texto.splitlines())
    feitos = converter_para_pdf([pasta / f"{nome}.docx" for nome in TEXTOS_DE_PDF], pasta / "pdf")
    return {pdf.stem: pdf for pdf in feitos}


@pytest.fixture
def entrada(tmp_path: Path) -> Path:
    pasta = tmp_path / "entrada"
    pasta.mkdir()
    return pasta


def _word(caminho: Path, linhas: list[str]) -> Path:
    documento = Document()
    for linha in linhas:
        documento.add_paragraph(linha)
    documento.save(str(caminho))
    return caminho


def _evolucao(caminho: Path, *leitos: str, exame: str = "BEG") -> Path:
    linhas = []
    for leito in leitos:
        linhas += [f"LEITO {leito} — FULANO FICTÍCIO", "Exame físico:", exame, "Plano terapêutico:", "Desmame."]
    return _word(caminho, linhas)


def _folhas(caminho: Path, *rotacoes: int, largura: float = 72, altura: float = 144) -> Path:
    """PDF sem texto, como o escaneado: uma página por rotação."""
    with pdfium.PdfDocument.new() as pdf:
        for rotacao in rotacoes:
            pdf.new_page(largura, altura).set_rotation(rotacao)
        pdf.save(caminho)
    return caminho


@pytest.mark.parametrize(
    ("nome", "tipo"),
    [
        ("01-01-26-UTI2-Controles.pdf", "controles"),
        ("sinais vitais.jpg", "controles"),
        ("balanço.pdf", "controles"),
        ("prescrições.pdf", "prescricao"),
        ("labs.pdf", "laboratorio"),
        ("exames do dia.pdf", "laboratorio"),
        ("laudo.pdf", "laboratorio"),
        ("01-01-26-uti2-evoluções.docx", "evolucao_anterior"),
        ("evolucao com exames.docx", "evolucao_anterior"),  # evolução ganha das outras
        ("leito03-admissao.pdf", "admissao"),
        ("Admissão leito 03.docx", "admissao"),
        ("admissao-exames.pdf", "laboratorio"),
        ("plantao de ontem.docx", "evolucao_anterior"),
        ("anotacoes.txt", "evolucao_anterior"),
        ("foto.jpg", "outro"),
        ("leia-me.md", "outro"),
    ],
)
def test_tipo_pelo_nome_do_arquivo(tmp_path: Path, nome: str, tipo: str):
    arquivo = tmp_path / nome
    if arquivo.suffix == ".pdf":
        _folhas(arquivo, 0)
    assert classificar_arquivo(arquivo) == tipo


@pytest.mark.parametrize(
    ("nome", "tipo"),
    [
        ("scan-1", "controles"),
        ("scan-2", "prescricao"),
        ("scan-3", "laboratorio"),
        ("scan-4", "admissao"),  # a admissão cita exames e continua admissão
        ("scan-5", "outro"),
    ],
)
def test_nome_sem_pista_o_tipo_sai_do_texto_da_primeira_pagina(pdfs: dict[str, Path], nome: str, tipo: str):
    assert classificar_arquivo(pdfs[nome]) == tipo


def test_inventario_da_entrada(entrada: Path, tmp_path: Path, pdfs: dict[str, Path]):
    _folhas(entrada / "controles.pdf", 0, 0)
    shutil.copy(pdfs["labs 11.11.26 leito 05"], entrada / "labs.pdf")
    _evolucao(entrada / "evolucoes.docx", "05")
    (entrada / ".oculto").write_text("x")
    (entrada / "subpasta").mkdir()

    inventario = organizar_material(entrada, tmp_path / "preparo")

    gravado = json.loads((tmp_path / "preparo" / "inventario.json").read_text(encoding="utf-8"))
    assert gravado == inventario.model_dump(exclude_none=True)
    assert gravado == {
        "arquivos": [
            {
                "arquivo": "controles.pdf",
                "tipo": "controles",
                "paginas": 2,
                "saidas": [
                    "controles/controles/controles-1.png",
                    "controles/controles/controles-1-cima.png",
                    "controles/controles/controles-1-baixo.png",
                    "controles/controles/controles-2.png",
                    "controles/controles/controles-2-cima.png",
                    "controles/controles/controles-2-baixo.png",
                ],
            },
            {
                "arquivo": "evolucoes.docx",
                "tipo": "evolucao_anterior",
                "leitos": ["05"],
                "saidas": ["evolucao_anterior.json"],
            },
            {
                "arquivo": "labs.pdf",
                "tipo": "laboratorio",
                "paginas": 1,
                "leitos": ["05"],
                "saidas": ["laboratorio/labs.txt"],
            },
        ],
        "leitos": {"05": {"evolucao_anterior": True, "laboratorio": True}},
        "pares_de_controles": [{"arquivo": "controles.pdf", "paginas": [1, 2], "leito": "?"}],
        "avisos": ["nenhum arquivo de prescrição na entrada"],
    }
    for arquivo in gravado["arquivos"]:
        assert all((tmp_path / "preparo" / saida).is_file() for saida in arquivo["saidas"])


def test_folha_de_controle_a_150_dpi_e_metades_a_300_com_a_rotacao(entrada: Path, tmp_path: Path):
    _folhas(entrada / "controles.pdf", 0, 90)
    organizar_material(entrada, tmp_path / "preparo")
    pasta = tmp_path / "preparo" / "controles" / "controles"
    tamanhos = {}
    for imagem in pasta.iterdir():
        with Image.open(imagem) as aberta:
            tamanhos[imagem.name] = aberta.size
    assert tamanhos == {
        "controles-1.png": (150, 300),
        "controles-1-cima.png": (300, 360),
        "controles-1-baixo.png": (300, 360),
        "controles-2.png": (300, 150),  # folha escaneada deitada: a largura sai inteira
        "controles-2-cima.png": (600, 210),
        "controles-2-baixo.png": (600, 210),
    }


def test_prescricao_sai_a_200_dpi_uma_imagem_por_pagina(entrada: Path, tmp_path: Path):
    _folhas(entrada / "prescricoes.pdf", 0, 0, 0)
    (item,) = organizar_material(entrada, tmp_path / "preparo").arquivos
    assert item.saidas == [f"prescricao/prescricoes/prescricoes-{n}.png" for n in (1, 2, 3)]
    with Image.open(tmp_path / "preparo" / item.saidas[0]) as pagina:
        assert pagina.size == (200, 400)


def test_numero_impar_de_folhas_de_controle_vira_aviso(entrada: Path, tmp_path: Path):
    _folhas(entrada / "controles.pdf", 0, 0, 0)
    inventario = organizar_material(entrada, tmp_path / "preparo")
    assert [par.paginas for par in inventario.pares_de_controles] == [[1, 2], [3]]
    assert (
        "controles.pdf: 3 páginas (ímpar) — o par sinais vitais + balanço de algum leito está incompleto"
        in inventario.avisos
    )


def test_pares_de_controles_e_leitos_da_evolucao_em_numero_diferente_vira_aviso(entrada: Path, tmp_path: Path):
    _folhas(entrada / "controles.pdf", 0, 0)
    _evolucao(entrada / "evolucoes.docx", "05", "06")
    avisos = organizar_material(entrada, tmp_path / "preparo").avisos
    assert "1 par(es) de folhas de controle para 2 leito(s) nas evoluções" in avisos


def test_laudos_com_ponto_no_nome_nao_dividem_o_mesmo_texto(entrada: Path, tmp_path: Path, pdfs: dict[str, Path]):
    for leito in ("05", "06"):
        nome = f"labs 11.11.26 leito {leito}"
        shutil.copy(pdfs[nome], entrada)
    inventario = organizar_material(entrada, tmp_path / "preparo")
    textos = [(tmp_path / "preparo" / a.saidas[0]).read_text(encoding="utf-8") for a in inventario.arquivos]
    assert ["CINCO" in textos[0], "SEIS" in textos[1]] == [True, True]
    assert [a.leitos for a in inventario.arquivos] == [["05"], ["06"]]


def test_leito_da_evolucao_sem_laudo_do_dia_vira_aviso(entrada: Path, tmp_path: Path, pdfs: dict[str, Path]):
    shutil.copy(pdfs["labs 11.11.26 leito 05"], entrada / "labs.pdf")
    _evolucao(entrada / "evolucoes.docx", "05", "07")
    avisos = organizar_material(entrada, tmp_path / "preparo").avisos
    assert [aviso for aviso in avisos if "sem laboratório" in aviso] == ["L07: sem laboratório do dia no laudo"]


def test_um_arquivo_de_evolucao_por_leito_ficam_todos(entrada: Path, tmp_path: Path):
    _evolucao(entrada / "evolucao-leito98.docx", "98", exame="REG")
    (entrada / "evolucao-leito99.md").write_text("LEITO 99 — FULANA\nPeso: 70 kg\nExame físico:\nBEG", encoding="utf-8")
    organizar_material(entrada, tmp_path / "preparo")
    lidos = json.loads((tmp_path / "preparo" / "evolucao_anterior.json").read_text(encoding="utf-8"))
    assert lidos == {
        "98": {
            "nome": "FULANO FICTÍCIO",
            "exame_fisico": ["REG"],
            "plano_anterior": ["Desmame."],
            "laboratorio_anterior": [],
        },
        "99": {
            "nome": "FULANA",
            "exame_fisico": ["BEG"],
            "plano_anterior": [],
            "laboratorio_anterior": [],
            "peso_kg": 70,
        },
    }


def test_mesmo_leito_em_dois_arquivos_vira_aviso_e_fica_o_ultimo(entrada: Path, tmp_path: Path):
    _evolucao(entrada / "evolucao-a.docx", "99", exame="do A")
    _evolucao(entrada / "evolucao-b.docx", "99", exame="do B")
    avisos = organizar_material(entrada, tmp_path / "preparo").avisos
    assert (
        "L99: está em evolucao-a.docx e em evolucao-b.docx; no evolucao_anterior.json ficou o de evolucao-b.docx"
        in avisos
    )
    lidos = json.loads((tmp_path / "preparo" / "evolucao_anterior.json").read_text(encoding="utf-8"))
    assert lidos["99"]["exame_fisico"] == ["do B"]


def test_admissao_em_word_tambem_e_evolucao_anterior(entrada: Path, tmp_path: Path):
    _word(
        entrada / "admissao-leito02.docx",
        ["02 - FULANO FICTÍCIO", "Exame Físico Geral:", "- REG", "Plano terapêutico:", "x"],
    )
    inventario = organizar_material(entrada, tmp_path / "preparo")
    assert [(a.tipo, a.leitos) for a in inventario.arquivos] == [("admissao", ["02"])]
    assert inventario.leitos["02"].evolucao_anterior
    assert "nenhum arquivo de evolução anterior na entrada" not in inventario.avisos


def test_entrada_vazia_avisa_o_que_falta(entrada: Path, tmp_path: Path):
    assert organizar_material(entrada, tmp_path / "preparo").avisos == [
        f"nenhum arquivo de {falta} na entrada"
        for falta in ("evolução anterior", "controles", "prescrição", "laboratório")
    ]


def test_subcomando_mostra_arquivos_avisos_e_onde_esta_o_inventario(entrada: Path, tmp_path: Path):
    _folhas(entrada / "controles.pdf", 0, 0)
    _evolucao(entrada / "evolucoes.docx", "05", "06")
    saida = tmp_path / "preparo"

    resultado = CliRunner().invoke(app, ["organizar-material", str(entrada), "--saida", str(saida)])

    assert resultado.exit_code == 0, resultado.output
    assert resultado.output.splitlines() == [
        "controles.pdf: controles, 2 pág.",
        "evolucoes.docx: evolucao_anterior, leitos 05, 06",
        "aviso: nenhum arquivo de prescrição na entrada",
        "aviso: nenhum arquivo de laboratório na entrada",
        "aviso: 1 par(es) de folhas de controle para 2 leito(s) nas evoluções",
        f"inventário: {saida / 'inventario.json'}",
    ]


def test_texto_em_codificacao_desconhecida_sai_2_e_diz_o_arquivo(entrada: Path, tmp_path: Path):
    (entrada / "evolucoes.txt").write_bytes(b"LEITO 05\nExame f\x81sico:\n")  # 0x81 não existe em UTF-8 nem no cp1252
    resultado = CliRunner().invoke(app, ["organizar-material", str(entrada), "--saida", str(tmp_path / "preparo")])
    assert (resultado.exit_code, resultado.output) == (2, "evolucoes.txt não está em UTF-8: salve de novo em UTF-8\n")
