"""Painel de exames fora do formato: motivo em português e saída 2, sem traceback."""

import json

import pytest
from typer.testing import CliRunner

from plantao.exames.painel_de_exames import PainelDaInternacao, PainelDaSerie, ler_painel
from plantao.linha_de_comando import app

PACIENTE = {"leito": "09", "nome": "PACIENTE FICTICIO", "desde": "2030-01-09", "exames": [], "valores": []}
PAINEL = {"gerado_em": "2030-01-10T15:04:00Z", "referencia": "2030-01-10T15:04:00Z", "pacientes": [PACIENTE]}


def painel_com(**do_paciente):
    return PAINEL | {"pacientes": [PACIENTE | do_paciente]}


def sem(dados, campo):
    return {nome: valor for nome, valor in dados.items() if nome != campo}


def rodar(pasta, comando, conteudo):
    arquivo = pasta / "painel.json"
    arquivo.write_text(conteudo if isinstance(conteudo, str) else json.dumps(conteudo), encoding="utf-8")
    opcoes = ["--saida", str(pasta / "x.xlsx")] if comando == "planilha-exames" else []
    rodada = CliRunner().invoke(app, [comando, str(arquivo), *opcoes])
    return rodada.exit_code, rodada.output.removeprefix(f"{arquivo} não é o painel de exames: ").strip()


@pytest.mark.parametrize("comando", ["serie-72h", "planilha-exames"])
@pytest.mark.parametrize(
    ("conteudo", "motivo"),
    [
        ("ERRO: entre no Banco de Resultados", "não é um JSON válido"),
        ([], "fora do formato"),
        (PAINEL | {"pacientes": []}, "nenhum paciente"),
        (sem(PAINEL, "pacientes"), "falta pacientes"),
        (PAINEL | {"pacientes": ["x"]}, "pacientes[1] fora do formato"),
    ],
)
def test_o_que_nao_e_painel_e_recusado_nos_dois_comandos(tmp_path, comando, conteudo, motivo):
    assert rodar(tmp_path, comando, conteudo) == (2, motivo)
    assert not (tmp_path / "x.xlsx").exists()


@pytest.mark.parametrize(
    ("conteudo", "motivo"),
    [
        ({"pacientes": []}, "falta gerado_em; falta referencia; nenhum paciente"),
        (PAINEL | {"referencia": "ontem"}, "referencia fora do formato"),
        (PAINEL | {"pacientes": [sem(PACIENTE, "exames")]}, "falta pacientes[1].exames"),
        (painel_com(exames=[{"nome": "UREIA"}]), "falta pacientes[1].exames[1].serie"),
        (
            painel_com(exames=[{"nome": "UREIA", "serie": "35 (31/02 08:00)"}]),
            "pacientes[1].exames[1].serie fora do formato",
        ),
        (painel_com(pendentes=[{"coleta": "ontem", "exames": []}]), "pacientes[1].pendentes[1].coleta fora do formato"),
    ],
)
def test_campo_que_a_planilha_usa(tmp_path, conteudo, motivo):
    assert rodar(tmp_path, "planilha-exames", conteudo) == (2, motivo)


def test_campo_que_a_serie_usa(tmp_path):
    sem_valores = PAINEL | {"pacientes": [sem(PACIENTE, "valores")]}
    assert rodar(tmp_path, "serie-72h", sem_valores) == (2, "falta pacientes[1].valores")


def test_nulo_e_campo_a_mais_nao_recusam():
    texto = json.dumps(painel_com(culturas=None, pendentes=None, valores=None, avisos=["x"], leito=9))
    assert ler_painel(texto, PainelDaInternacao).pacientes[0].culturas == []
    (paciente,) = ler_painel(texto, PainelDaSerie).pacientes
    assert (paciente.leito, paciente.valores) == ("9", [])
