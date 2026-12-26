"""Bordas das regras do plantão que faltavam: um passo além do limiar, a janela no limite, o dado que atravessa o motor
até o texto e o Word, e os códigos de saída pelo comando. Todo dado é inventado."""

import json

import pytest
from clinica.leito_minimo import FICHA, leito_minimo, meta_minima, plantao_minimo_com_ficha
from docx import Document
from ficha_cola.ler_ficha import colunas, ficha_do_leito
from typer.testing import CliRunner

from plantao.clinica.alertas_da_prescricao import checar
from plantao.clinica.janela_da_folha import janela_do_balanco, janela_efetiva
from plantao.clinica.sinais_vitais import resumir_vital
from plantao.contrato_do_plantao import AgregadoDoVital, Plantao
from plantao.documentos.conferir_documentos import conferir_word
from plantao.documentos.paginas_do_pdf import contar_paginas
from plantao.evolucao.texto_da_evolucao import texto_do_plantao
from plantao.ficha_cola.contexto_da_ficha import AjusteDaFicha, profilaxia_com_lamg
from plantao.ficha_cola.word_da_ficha import gerar_word_da_ficha
from plantao.linha_de_comando import app

# ── flags: um passo além do limiar ───────────────────────────────────────────


@pytest.mark.parametrize(
    ("nome", "valor", "flag"),
    [
        ("PAS", 89, "[1x < 90]"),
        ("PAD", 49, "[1x < 50]"),
        ("PAM", 64, "[1x < 65]"),
        ("FC", 101, "[1x > 100]"),
        ("FR", 21, "[1x > 20]"),
        ("SpO2", 91, "[1x < 92]"),
        ("TAX", 35.4, "[1x < 35,5]"),
        ("TAX", 37.9, "[1x > 37,8]"),
        ("Dx", 181, "[1x > 180]"),
        ("Dx", 69, "[1x < 70]"),
    ],
)
def test_um_passo_alem_do_limiar_ja_tem_flag(nome, valor, flag):
    assert resumir_vital(nome, [valor]).flags == [flag]


@pytest.mark.parametrize(("nome", "maximo", "minimo"), [("PAS", 130, 90), ("FC", 100, 60), ("TAX", 37.8, 35.5)])
def test_agregado_no_limiar_exato_nao_avisa(nome, maximo, minimo):
    resumo = resumir_vital(nome, AgregadoDoVital(max=maximo, min=minimo))
    assert (resumo.flags, resumo.avisos) == ([], [])


# ── janela real no limite ────────────────────────────────────────────────────


def aferido(*horas):
    return leito_minimo(vitais={"PAS": {hora: 100 for hora in horas}})


def test_folha_que_comeca_as_9_nao_e_24_h():
    janela, avisos = janela_efetiva(aferido("09", "11", "13", "15", "17", "19", "21", "23", "01", "03", "05"),
                                    meta_minima())  # fmt: skip
    assert janela == "09 - 05 h"
    assert avisos[0].startswith("ALERTA:") and "faltou o começo do diurno" in avisos[0]


def test_folha_que_acaba_as_3_nao_e_24_h():
    janela, avisos = janela_efetiva(aferido("07", "09", "11", "13", "15", "17", "19", "21", "23", "01", "03"),
                                    meta_minima())  # fmt: skip
    assert (janela, len(avisos)) == ("07 - 03 h", 1)
    assert "faltou o fim do noturno" in avisos[0]


@pytest.mark.parametrize(("ultima", "janela"), [("03", "07 - 04 h"), ("04", "24 h")])
def test_balanco_so_e_24_h_quando_a_ultima_celula_chega_as_05(ultima, janela):
    leito = leito_minimo(ganhos=[{"nome": "dieta", "serie": {"07": 50, ultima: 50}}])
    assert janela_do_balanco(leito, meta_minima(), "24 h") == janela


# ── o que a regra faz tem de chegar ao texto e ao Word ───────────────────────


def test_gaso_na_evolucao_sai_com_a_coleta_e_sem_o_resto_do_gasometro():
    gaso = "Gaso (01/01 00:34): pH 7,31 / pCO2 34 / Na 126 / K 3,1 / Hb 6,2 / Hct 19 / Glicose 402 / Lac 3,1"
    texto, _ = texto_do_plantao(Plantao(meta=meta_minima(), leitos=[leito_minimo(laboratorio=[gaso])]))
    assert [linha for linha in texto.splitlines() if linha.startswith("Gaso")] == [
        "Gaso (01/01 00:34): pH 7,31 / pCO2 34 / Lactato 3,1"
    ]
    assert not {"126", "6,2", "Hct", "402"} & set(texto.replace("\n", " ").split())


def test_ibp_escrito_no_tgi_sai_em_profilaxia_no_word():
    sistemas = [["TGI", ["Pantozol (pantoprazol) 40 mg EV", "Bromoprida 10 mg EV"]]]
    _, prescricao, _ = colunas(ficha_do_leito(leito_minimo(ficha=FICHA | {"sistemas": sistemas}), meta_minima()))
    assert prescricao[prescricao.index("TGI") :] == [
        "TGI",
        "Bromoprida 10 mg EV",
        "PROFILAXIA",
        "Pantozol (pantoprazol) 40 mg EV",
    ]


@pytest.mark.parametrize(
    "droga",
    ["pantoprazol", "Pantozol", "Omeprazol", "Losec", "Esomeprazol", "Nexium", "Lansoprazol", "Ranitidina",
     "Famotidina"],
)  # fmt: skip
def test_cada_ibp_e_anti_h2_reconhecido_vai_para_profilaxia(droga):
    assert profilaxia_com_lamg([("TGI", [f"{droga} 40 mg"])]) == [("PROFILAXIA", [f"{droga} 40 mg"])]


@pytest.mark.parametrize("acm", [["ACM", ["Omeprazol 40 mg"]], ["TGI", ["Omeprazol 40 mg a critério médico"]]])
def test_item_acm_nao_entra_na_contagem_de_drogas(acm):
    em_uso = ["PROFILAXIA", ["Pantoprazol 40 mg", "Clexane (enoxaparina) 40 mg"]]
    assert checar(leito_minimo(ficha=FICHA | {"sistemas": [em_uso, acm]})) == []


@pytest.mark.parametrize("corpo", [9.5, 9])
def test_ficha_apertada_continua_em_times_sem_cor_e_nos_tamanhos_aprovados(tmp_path, corpo):
    leito = leito_minimo(
        vitais={"PAS": [120, 80]},
        ficha=FICHA | {"sistemas": [["ACM", ["Xarelto 20 mg"]]], "vigiar": ["**Lactato**"]},
    )
    ajuste = AjusteDaFicha(corpo=corpo, denso=True, exame_compacto=True, sn_na_coluna_3=True)
    caminho = gerar_word_da_ficha(Plantao(meta=meta_minima(), leitos=[leito]), tmp_path / "f.docx", {"99": ajuste})
    assert Document(str(caminho)).paragraphs
    assert conferir_word(caminho, evolucao=False) == []


# ── códigos de saída e uma folha por leito, pelo comando ─────────────────────


def rodar_gerar(tmp_path, leitos):
    dados = plantao_minimo_com_ficha()
    dados["leitos"] = leitos
    arquivo = tmp_path / "plantao.json"
    arquivo.write_text(json.dumps(dados), encoding="utf-8")
    return CliRunner().invoke(app, ["gerar", str(arquivo), "--saida", str(tmp_path / "saida")])


def leito_em_json(numero, pendencias=0):
    leito = plantao_minimo_com_ficha()["leitos"][0]
    return leito | {"leito": numero, "ficha": FICHA | {"vigiar": [f"Pendência {n}" for n in range(pendencias)]}}


def test_dois_leitos_dao_duas_folhas_e_sai_0(tmp_path):
    rodada = rodar_gerar(tmp_path, [leito_em_json("01", 3), leito_em_json("02", 3)])
    assert rodada.exit_code == 0, rodada.output
    (ficha,) = (tmp_path / "saida").glob("*ficha-cola*.pdf")
    assert contar_paginas(ficha) == 2


def test_comando_gerar_sai_3_e_acusa_so_o_leito_que_nao_coube(tmp_path):
    rodada = rodar_gerar(tmp_path, [leito_em_json("01", 3), leito_em_json("02", 80)])
    assert rodada.exit_code == 3, rodada.output
    assert "ERRO: leito(s) 02 não couberam" in rodada.output
    assert "leito 01 não coube" not in rodada.output
