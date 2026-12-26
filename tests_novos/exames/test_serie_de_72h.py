"""Laboratório seriado de 72 h da ficha-cola, a partir do painel de exames."""

import json
import re
from datetime import date, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from plantao.exames import serie_de_72h
from plantao.exames.serie_de_72h import (
    LARGURA_DA_COLUNA_CM,
    ORDEM_DOS_EXAMES,
    bloco,
    largura_cm,
    ler_valores,
    parear,
    serie,
    series_do_painel,
)
from plantao.linha_de_comando import app

BUSCA_NO_SITE = Path(__file__).parents[2] / "exames-laboratorio" / "buscar_no_site.js"


@pytest.fixture(autouse=True)
def largura_fixa_por_caractere(monkeypatch):
    """O corte das linhas não pode depender da fonte instalada."""
    monkeypatch.setattr(serie_de_72h, "largura_cm", lambda texto: len(texto) * 0.14)


def painel(*valores, leito="09"):
    """Cada valor é "dd hh:mm" (UTC, jan/2030), sigla, valor, grupo do laudo."""
    crus = [[f"2030-01-{quando[:2]}T{quando[3:]}:00.000Z", *resto] for quando, *resto in valores]
    return {"pacientes": [{"leito": leito, "nome": "PACIENTE FICTICIO", "valores": crus}]}


TRES_DIAS = (
    ("07 03:00", "HB", "10,10", "HEMOGRAMA"),
    ("08 03:00", "HB", "9,60", "HEMOGRAMA"),
    ("08 03:00", "PLAQ", "248.000", "HEMOGRAMA"),
    ("08 03:00", "UR", "135,3", "UREIA"),
    ("08 03:00", "CR", "1,2", "CREATININA"),
    ("09 03:00", "HB", "7,80", "HEMOGRAMA"),
    ("09 03:00", "PLAQ", "237.000", "HEMOGRAMA"),
    ("09 03:00", "UR", "133,9", "UREIA"),
    ("09 03:00", "CR", "1,4", "CREATININA"),
    ("10 03:20", "HB", "8,30", "HEMOGRAMA"),
    ("10 03:20", "PLAQ", "247.000", "HEMOGRAMA"),
    ("10 03:20", "UR", "143,1", "UREIA"),
    ("10 03:20", "CR", "1,1", "CREATININA"),
)


def bloco_do(dados, **opcoes):
    por_leito, avisos = ler_valores(dados)
    assert avisos == []
    return bloco(por_leito["09"], ate=date(2030, 1, 10), **opcoes)


def test_tres_dias_ate_a_ultima_coleta():
    assert bloco_do(painel(*TRES_DIAS)) == {
        "lab_titulo": "LABORATÓRIO 08/01 => 09/01 => 10/01",
        "lab": [
            "Hb 9,6 => 7,8 => 8,3 | Plaq 248 => 237 => 247 mil",
            "Ur 135,3 => 133,9 => 143,1 | Cr 1,2 => 1,4 => 1,1",
        ],
    }


def test_dia_sem_o_exame_mantem_a_serie_alinhada_com_as_datas():
    assert serie([{}, {"P": "5,6"}, {"P": "5,2"}], "P") == "— => 5,6 => 5,2"
    assert serie([{}, {}], "P") is None


def test_da_gasometria_so_entram_os_sete_itens_da_gaso():
    da_gaso = [("10 08:00", s, v, "GASOMETRIA STAT") for s, v in (("HB", "6,1"), ("NA", "150"), ("pH", "7,297"))]
    linhas = bloco_do(painel(*TRES_DIAS, *da_gaso))["lab"]
    assert "Hb 9,6 => 7,8 => 8,3 | Plaq 248 => 237 => 247 mil" in linhas
    assert "pH — => — => 7,30" in linhas
    assert not any(linha.startswith("Na") for linha in linhas)


def test_vale_a_ultima_coleta_do_dia_e_a_gaso_nao_vence_o_laboratorio_central():
    dados = painel(
        ("10 13:00", "CA", "8,8", "CÁLCIO"),
        ("10 21:00", "CA", "8,9", "CÁLCIO"),
        ("10 13:00", "Lactato", "2,1", "LACTATO"),
        ("10 22:00", "Lactato", "1,9", "GASOMETRIA STAT"),
    )
    assert bloco_do(dados)["lab"] == ["Ca 8,9", "Lac 2,1"]


def test_por_coleta_mostra_as_horas():
    dados = painel(
        ("10 13:27", "CA", "8,8", "CÁLCIO"),
        ("10 13:27", "CAI", "0,96", "CÁLCIO"),
        ("10 21:52", "CA", "8,9", "CÁLCIO"),
        ("10 21:52", "CAI", "0,98", "CÁLCIO"),
    )
    assert bloco_do(dados, por_coleta=True) == {
        "lab_titulo": "LABORATÓRIO 10/01 10 h => 10/01 18 h",
        "lab": ["Coletas 10/01 10 h · 10/01 18 h", "Ca 8,8 => 8,9 | CaI 0,96 => 0,98"],
    }


def test_dia_sem_coleta_na_janela_aparece_no_titulo():
    assert (
        bloco_do(painel(("09 13:00", "K", "4,1", "POTASSIO")))["lab_titulo"] == "LABORATÓRIO 09/01 (10/01 sem coleta)"
    )


def test_leito_so_com_coleta_mais_velha_que_a_janela_fica_sem_bloco():
    assert bloco_do(painel(("07 13:00", "K", "4,1", "POTASSIO"))) is None


@pytest.mark.parametrize(
    ("sigla", "do_laudo", "na_ficha"),
    [
        ("HB", "9,00", "9,0"),
        ("NA", "138,0", "138"),
        ("pH", "7,297", "7,30"),
        ("pH", "7,375", "7,38"),
        ("pH", "7,4", "7,4"),
        ("PLAQ", "205.000", "205"),
        ("PLAQ", "950", "950"),
        ("CAI", "1,00", "1,00"),
        ("K", " 4,1 ", "4,1"),
        ("PCR", "< 0,6", "< 0,6"),
    ],
)
def test_casas_de_cada_exame(sigla, do_laudo, na_ficha):
    assert serie([{sigla: do_laudo}], sigla) == na_ficha


def test_hora_da_coleta_e_a_de_brasilia():
    (coleta,) = ler_valores(painel(("10 02:30", "K", "4,1", "POTASSIO")))[0]["09"]
    assert (coleta.quando, coleta.valores) == (datetime(2030, 1, 9, 23, 30), {"K": "4,1"})


def test_paciente_sem_leito_e_valor_fora_do_formato_viram_aviso():
    dados = painel(("10 03:00", "K", "4,1", "POTASSIO"), leito="9")
    dados["pacientes"][0]["valores"].append(["ontem", "K", "4,0", "POTASSIO"])
    dados["pacientes"].append({"leito": "", "nome": "SEM LEITO", "valores": []})
    por_leito, avisos = ler_valores(dados)
    assert list(por_leito) == ["09"]
    assert len(avisos) == 2


def test_a_janela_termina_na_coleta_mais_recente_de_todos_os_leitos():
    dados = painel(("09 13:00", "K", "4,1", "POTASSIO"), leito="02")
    dados["pacientes"] += painel(("10 13:00", "K", "3,9", "POTASSIO"), leito="01")["pacientes"]
    blocos, _ = series_do_painel(dados)
    assert list(blocos) == ["01", "02"]
    assert blocos["02"]["lab_titulo"] == "LABORATÓRIO 09/01 (10/01 sem coleta)"


def test_exames_afins_dividem_a_linha_so_quando_cabem():
    assert parear(["Na 139", "K 4,1", "Mg 2"]) == ["Na 139 | K 4,1", "Mg 2"]
    comprido = "Na " + " => ".join(["139"] * 8)
    assert parear([comprido, "K 4,1"]) == [comprido, "K 4,1"]
    assert parear(["K 4,1", "Na 139"]) == ["K 4,1", "Na 139"]


def test_a_aba_do_site_manda_so_as_siglas_da_serie():
    achado = re.search(r"SIGLAS_72H = new Set\(\[([^\]]*)\]\)", BUSCA_NO_SITE.read_text(encoding="utf-8"))
    assert achado
    assert set(re.findall(r"'([^']+)'", achado[1])) == {sigla for sigla, _ in ORDEM_DOS_EXAMES}


@pytest.mark.parametrize("pasta", [None, "pasta-sem-fonte"])
def test_medida_do_texto_com_a_fonte_ou_na_estimativa(pasta, tmp_path, monkeypatch):
    if pasta:
        monkeypatch.setenv("PLANTAO_PASTA_DAS_FONTES", str(tmp_path))
    linha = "Hb 9,6 => 7,8 => 8,3   |   Plaq 248 => 237 => 247 mil"
    assert LARGURA_DA_COLUNA_CM - 1.5 < largura_cm(linha) < LARGURA_DA_COLUNA_CM


def test_comando_serie_72h(tmp_path):
    arquivo = tmp_path / "painel.json"
    arquivo.write_text(json.dumps(painel(*TRES_DIAS)), encoding="utf-8")
    texto = CliRunner().invoke(app, ["serie-72h", str(arquivo)])
    assert texto.exit_code == 0
    assert "== 09  LABORATÓRIO 08/01 => 09/01 => 10/01" in texto.output
    em_json = CliRunner().invoke(app, ["serie-72h", str(arquivo), "--json"])
    assert json.loads(em_json.stdout)["09"]["lab"][0] == "Hb 9,6 => 7,8 => 8,3 | Plaq 248 => 237 => 247 mil"
