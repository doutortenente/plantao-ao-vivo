"""O que o plantão copia da evolução anterior, por leito."""

from pathlib import Path

import pytest
from docx import Document

from plantao.material.ler_evolucao_anterior import ler_evolucao_anterior, linhas_do_arquivo


def _nome_lido(cabecalho: str) -> str:
    leitos, _ = ler_evolucao_anterior([cabecalho, "Exame físico:", "BEG"])
    return leitos["03"].nome


def test_word_da_evolucao_devolve_cada_secao_do_leito(tmp_path: Path):
    documento = Document()
    for linha in (
        "LEITO 99 — FULANO FICTÍCIO (F.F.) — D2 UTI — 01/01/2026 diurno",
        "Sinais vitais + balanço 24 h:",
        "Peso: 66,5 kg | Altura: 153 cm | Peso predito: 46 kg (VC 6 - 8 ml/kg: 276 - 368 ml)",
        "PAS: 120 - 90",
        "Laboratório:",
        "UR 40 -> 50 | CR 1,0 -> 1,2",
        "CLCR (Cockcroft-Gault): 60 ml/min",
        "Exame físico:",
        "Neurológico: RASS 0.",
        "",
        "  Cardiovascular: RCR 2T.  ",
        "Eventos 24 h:",
        "Extubado.",
        "Plano terapêutico e Condutas:",
        "1. Suspendo Tramal.",
    ):
        documento.add_paragraph(linha)
    documento.save(str(tmp_path / "evolucao.docx"))

    leitos, avisos = ler_evolucao_anterior(linhas_do_arquivo(tmp_path / "evolucao.docx"))

    assert avisos == []
    assert {numero: leito.model_dump() for numero, leito in leitos.items()} == {
        "99": {
            "nome": "FULANO FICTÍCIO",
            "exame_fisico": ["Neurológico: RASS 0.", "Cardiovascular: RCR 2T."],
            "plano_anterior": ["1. Suspendo Tramal."],
            "laboratorio_anterior": ["UR 40 -> 50 | CR 1,0 -> 1,2"],
            "peso_kg": 66.5,
            "altura_cm": 153,
        }
    }


@pytest.mark.parametrize(
    ("cabecalho", "nome"),
    [
        ("LEITO 03 — BELTRANO FICTÍCIO — D2 UTI", "BELTRANO FICTÍCIO"),
        ("LEITO 03 — BELTRANO FICTÍCIO (B.F.) — D2 UTI — 01/01/2026 diurno", "BELTRANO FICTÍCIO"),
        ("03 - FULANO FICTÍCIO", "FULANO FICTÍCIO"),
        ("LEITO 03 – ANA FICTÍCIO-LIMA, 60 anos", "ANA FICTÍCIO-LIMA"),
        ("LEITO 03: ANA FICTÍCIO 60F", "ANA FICTÍCIO"),
        ("LEITO 03 | JOSE PEREIRA", "JOSE PEREIRA"),
        ("LEITO 03 (JOSE PEREIRA)", "JOSE PEREIRA"),
        ("LEITO 03, JOSE PEREIRA", "JOSE PEREIRA"),
        ("LEITO 03 / JOSE PEREIRA", "JOSE PEREIRA"),
        ("LEITO 03 — 60 anos JOSE PEREIRA", "JOSE PEREIRA"),
        ("LEITO 03 — 60a 3m, M, JOSE PEREIRA", "JOSE PEREIRA"),
        ("LEITO 03 — UTI 2 JOSE PEREIRA", "JOSE PEREIRA"),
        ("LEITO 03 — D2 UTI — JOSE PEREIRA — 01/01/2026", "JOSE PEREIRA"),
        ("LEITO 03 — UTI 2 — M. SILVA", "M. SILVA"),  # inicial não é sexo
        ("LEITO 03 — Nome: MARIA SILVA", "MARIA SILVA"),
        ("LEITO 03 — Paciente: MARIA SILVA, 60 anos", "MARIA SILVA"),
        ("LEITO 03 — 60F — Nome do paciente: MARIA SILVA", "MARIA SILVA"),
        ("03 - Paciente: MARIA SILVA", "MARIA SILVA"),
        ("LEITO 03 — PACIENTE FICTÍCIO", "PACIENTE FICTÍCIO"),  # sem ":" não é rótulo
    ],
)
def test_nome_sai_de_qualquer_ponto_do_cabecalho(cabecalho: str, nome: str):
    assert _nome_lido(cabecalho) == nome


@pytest.mark.parametrize(
    "cabecalho",
    [
        "LEITO 03",
        "LEITO 03 — ? — D2 UTI",
        "LEITO 03 — D2 UTI",
        "LEITO 03 — D? UTI",
        "LEITO 03 — Nome: ",
        "LEITO 03 — UTI 2 — 60 anos",
        "LEITO 03 — D2 UTI — 01/01/2026 diurno",
        "LEITO 03 — ? — D2 UTI — 01/01/2026 noturno",
    ],
)
def test_cabecalho_sem_nome_da_nome_vazio(cabecalho: str):
    assert _nome_lido(cabecalho) == ""


@pytest.mark.parametrize(
    ("linha", "peso_kg", "altura_cm"),
    [
        ("Peso: 66,5 kg | Altura: 153 cm | Peso predito: 46 kg", 66.5, 153),
        ("Peso: 70 kg", 70, None),
        ("Peso: 81 kg (balança, leito, 30/10/2026) | Altura: 160 cm", 81, 160),
        ("Peso: 66,50 kg", 66.5, None),
        ("Peso predito: 46 kg", None, None),
    ],
)
def test_peso_e_altura_do_bloco_de_sinais_vitais(linha: str, peso_kg: float | None, altura_cm: float | None):
    leitos, _ = ler_evolucao_anterior(["LEITO 11 — FULANA", "Sinais vitais + balanço 24 h:", linha])
    assert (leitos["11"].peso_kg, leitos["11"].altura_cm) == (peso_kg, altura_cm)


def test_peso_e_altura_que_faltam_nao_vao_para_o_json():
    leitos, _ = ler_evolucao_anterior(["LEITO 12 — BELTRANA", "Peso: 70 kg"])
    assert leitos["12"].model_dump_json(exclude_none=True) == (
        '{"nome":"BELTRANA","exame_fisico":[],"plano_anterior":[],"laboratorio_anterior":[],"peso_kg":70}'
    )


def test_linha_que_comeca_com_peso_no_exame_e_no_plano_e_copiada():
    leitos, _ = ler_evolucao_anterior(
        [
            "LEITO 11 — FULANA",
            "Peso: 82 kg | Altura: 160 cm",
            "Exame físico:",
            "Peso: 80 kg, edema 3+/4+ em MMII",
            "Plano terapêutico e Condutas:",
            "Peso: 80 kg (ganho de 6 kg): furosemida 40 mg EV; suspendo Tramal",
        ]
    )
    assert leitos["11"].exame_fisico == ["Peso: 80 kg, edema 3+/4+ em MMII"]
    assert leitos["11"].plano_anterior == ["Peso: 80 kg (ganho de 6 kg): furosemida 40 mg EV; suspendo Tramal"]
    assert (leitos["11"].peso_kg, leitos["11"].altura_cm) == (82, 160)


def test_formato_da_admissao_junto_com_o_da_evolucao():
    leitos, avisos = ler_evolucao_anterior(
        [
            "02 - FULANO FICTÍCIO",
            "ADMISSÃO UTI 2 - 10-10-26",
            "Exame Físico Geral:",
            "- Geral: REG, corado.",
            "- Sistema Nervoso Central: ECG 15.",
            "Plano terapêutico e Condutas:",
            "1. Infeccioso:",
            "- Suspendo Rocefin;",
            "LEITO 3 — BELTRANO FICTÍCIO — D2 UTI",
            "Exame físico:",
            "Neurológico: RASS 0.",
            "Impressão / Problemas ativos:",
            "1. Pneumonia.",
        ]
    )
    assert list(leitos) == ["02", "03"]
    assert leitos["02"].exame_fisico == ["- Geral: REG, corado.", "- Sistema Nervoso Central: ECG 15."]
    assert leitos["02"].plano_anterior == ["1. Infeccioso:", "- Suspendo Rocefin;"]  # "1. Infeccioso:" não é título
    assert leitos["03"].exame_fisico == ["Neurológico: RASS 0."]  # a Impressão fecha a seção
    assert avisos == ["L03: plano da evolução anterior não reconhecido — o alerta de suspensos não roda"]


def test_titulo_com_cerquilha_fecha_e_abre_secao():
    leitos, avisos = ler_evolucao_anterior(
        ["LEITO 05", "Exame físico:", "BEG", "#Evolução:", "Narrativa.", "## Plano terapêutico:", "Desmame.", "#", "#:"]
    )
    assert leitos["05"].exame_fisico == ["BEG"]
    assert leitos["05"].plano_anterior == ["Desmame.", "#", "#:"]
    assert avisos == []


@pytest.mark.parametrize(
    "linha",
    [
        "Composição corporal: Altura 170 cm | Peso 70 kg",
        "Peso aprox.: 55kg.",
        "Exame Físico Geral: Altura 1,70 Peso 70 kg",
    ],
)
def test_linha_de_peso_nao_reconhecida_vira_aviso_sem_adivinhar(linha: str):
    leitos, avisos = ler_evolucao_anterior(["LEITO 5", linha, "Exame físico:", "BEG", "Plano terapêutico:", "Desmame."])
    assert (leitos["05"].peso_kg, leitos["05"].altura_cm) == (None, None)
    assert avisos == ["leito 05: linha de peso não reconhecida: copiar na mão"]


@pytest.mark.parametrize(
    "linha",
    ["Peso: 70 kg", "Peso predito: 46 kg", "Peso ideal 60 kg", "Perda de peso de 5 kg em 2 meses", "Peso: ?"],
)
def test_linha_que_nao_traz_peso_a_copiar_nao_avisa(linha: str):
    _, avisos = ler_evolucao_anterior(
        ["LEITO 05", linha, "Exame físico:", "Peso 80 kg", "Plano terapêutico:", "Peso 80 kg"]
    )
    assert avisos == []


@pytest.mark.parametrize(
    ("linha", "peso_kg"),
    [
        ("Peso: 48 kg | Altura: 1,45 m", 48),
        ("Peso: 48 kg | Altura: ~145 cm", 48),
        ("Altura: 1,45 m", None),
        ("Altura: 145 cm", None),  # sem o peso antes, também não é lida
        ("Altura 1,45", None),
    ],
)
def test_altura_nao_reconhecida_vira_aviso_sem_adivinhar(linha: str, peso_kg: int | None):
    leitos, avisos = ler_evolucao_anterior(["LEITO 5", linha, "Exame físico:", "BEG", "Plano terapêutico:", "Desmame."])
    assert (leitos["05"].peso_kg, leitos["05"].altura_cm) == (peso_kg, None)
    assert avisos == ["leito 05: linha de altura não reconhecida: copiar na mão"]


@pytest.mark.parametrize(
    "linha",
    ["Peso: 70 kg | Altura: 170 cm", "Peso: 70 kg | Altura: ?", "TOT 8,0, altura 22 cm", "Altura uterina 30 cm"],
)
def test_linha_sem_altura_a_copiar_nao_avisa(linha: str):
    _, avisos = ler_evolucao_anterior(
        ["LEITO 05", linha, "Exame físico:", "Altura 1,70", "Plano terapêutico:", "Altura 1,70"]
    )
    assert avisos == []


def test_leito_sem_exame_fisico_vira_aviso():
    _, avisos = ler_evolucao_anterior(["LEITO 05", "Plano terapêutico:", "Desmame."])
    assert avisos == ["L05: exame físico da evolução anterior não reconhecido — copiar na mão"]


def test_sem_cabecalho_de_leito_vira_aviso():
    leitos, avisos = ler_evolucao_anterior(["texto solto", "Exame físico:", "BEG"])
    assert leitos == {}
    assert avisos == ["nenhum leito reconhecido na evolução anterior (cabeçalho 'LEITO XX' ou 'XX - NOME')"]


@pytest.mark.parametrize("codificacao", ["utf-8", "utf-8-sig", "cp1252"])  # -sig: Bloco de Notas; cp1252: "ANSI"
@pytest.mark.parametrize("extensao", ["txt", "md"])
def test_texto_puro_salvo_em_qualquer_codificacao_do_windows(tmp_path: Path, codificacao: str, extensao: str):
    arquivo = tmp_path / f"evolucao.{extensao}"
    arquivo.write_bytes("LEITO 05\nExame físico:\nBEG, corado\n".encode(codificacao))
    assert linhas_do_arquivo(arquivo) == ["LEITO 05", "Exame físico:", "BEG, corado"]
