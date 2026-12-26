"""Contrato do JSON do plantão: campo, tipo, obrigatório e faixa. Regra clínica cruzada é testada em outro arquivo."""

import json

import pytest
from typer.testing import CliRunner

from plantao.contrato_do_plantao import ContratoInvalido, erros_do_contrato, ler_plantao
from plantao.linha_de_comando import app


def plantao_minimo():
    return {
        "meta": {"unidade": "UTI 2", "data": "01/01/2026", "turno": "diurno", "data_prescricao": "01/01"},
        "leitos": [
            {
                "leito": "04",
                "nome": "X",
                "idade_sexo": "40F",
                "dia_uti": "D1 UTI",
                "hd": "PAC",
                "alergia": "nega",
                "dispositivos": "SVD",
                "ficha": {"infusoes": [], "sistemas": [], "vigiar": [], "lab": []},
            }
        ],
    }


def erros_com(**campos_do_leito):
    dados = plantao_minimo()
    dados["leitos"][0].update(campos_do_leito)
    return erros_do_contrato(dados)


def erros_com_ficha(**campos_da_ficha):
    dados = plantao_minimo()
    dados["leitos"][0]["ficha"].update(campos_da_ficha)
    return erros_do_contrato(dados)


def erros_com_meta(**campos_da_meta):
    dados = plantao_minimo()
    dados["meta"].update(campos_da_meta)
    return erros_do_contrato(dados)


def erros_sem(*caminho):
    dados = plantao_minimo()
    onde = dados
    for parte in caminho[:-1]:
        onde = onde[parte]
    del onde[caminho[-1]]
    return erros_do_contrato(dados)


def gravar(pasta, dados):
    arquivo = pasta / "plantao.json"
    arquivo.write_text(json.dumps(dados), encoding="utf-8")
    return arquivo


def bomba(**campos):
    return [{"droga": "Hyponor", "ampolas": 4, "diluente_ml": 234, **campos}]


def test_plantao_minimo_nao_tem_erro():
    assert erros_do_contrato(plantao_minimo()) == []


# ── obrigatórios ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("campo", ["unidade", "data", "turno", "data_prescricao"])
def test_falta_campo_da_meta(campo):
    assert erros_sem("meta", campo) == [f"meta: falta {campo}"]
    assert erros_com_meta(**{campo: ""}) == [f"meta: falta {campo}"]


@pytest.mark.parametrize("campo", ["nome", "idade_sexo", "ficha"])
def test_falta_campo_do_leito(campo):
    assert erros_sem("leitos", 0, campo) == [f"leito 04: falta {campo}"]
    assert erros_com(**{campo: None}) == [f"leito 04: falta {campo}"]


def test_falta_o_numero_do_leito():
    assert erros_sem("leitos", 0, "leito") == ["leito ?: falta leito"]


@pytest.mark.parametrize("campo", ["infusoes", "sistemas", "vigiar", "lab"])
def test_falta_campo_da_ficha(campo):
    assert erros_sem("leitos", 0, "ficha", campo) == [f"leito 04: falta ficha.{campo}"]


def test_plantao_sem_leito():
    dados = plantao_minimo()
    dados["leitos"] = []
    assert erros_do_contrato(dados) == ["nenhum leito no JSON"]
    del dados["leitos"]
    assert erros_do_contrato(dados) == ["nenhum leito no JSON"]


def test_o_que_deveria_ser_objeto():
    assert erros_do_contrato([]) == ["o plantão tem de ser um objeto com campos"]
    dados = plantao_minimo()
    dados["leitos"] = [1]
    assert erros_do_contrato(dados) == ["leito ?: tem de ser um objeto com campos"]
    assert erros_com(prescricao_lida="") == ["leito 04: prescricao_lida tem de ser um objeto com campos"]


def test_dia_de_uti_pode_sair_da_admissao():
    assert erros_sem("leitos", 0, "dia_uti") == ["leito 04: falta dia_uti (ou admissao_uti)"]
    assert erros_com(dia_uti=None, admissao_uti="01/01/2026") == []


def test_cabecalho_vem_do_leito_ou_da_ficha():
    assert erros_sem("leitos", 0, "hd") == ["leito 04: falta hd (ou ficha.hd)"]
    dados = plantao_minimo()
    del dados["leitos"][0]["hd"], dados["leitos"][0]["dispositivos"]
    dados["leitos"][0]["ficha"].update(hd="PAC", disp="SVD")
    assert erros_do_contrato(dados) == []


def test_sem_alergia_a_mensagem_diz_o_que_escrever():
    erros = erros_sem("leitos", 0, "alergia")
    assert erros == [
        'leito 04: falta alergia (ou ficha.alergia): se não houver alergia, escreva "nega"; se não souber, "?"'
    ]


def test_todos_os_erros_saem_juntos():
    dados = plantao_minimo()
    del dados["meta"]["turno"]
    dados["leitos"][0].update(peso_kg=700, altura_cm=17)
    assert erros_do_contrato(dados) == [
        "meta: falta turno",
        "leito 04: peso_kg fora da faixa 30-250",
        "leito 04: altura_cm fora da faixa 120-230",
    ]


# ── campos desconhecidos e aposentados ───────────────────────────────────────


def test_campo_desconhecido_e_erro():
    assert erros_com(pesokg=66) == ["leito 04: campo desconhecido: pesokg"]
    assert erros_com_ficha(vigia=[]) == ["leito 04: campo desconhecido: ficha.vigia"]
    assert erros_com_meta(hospital="X") == ["meta: campo desconhecido: hospital"]
    assert erros_com(vitais={"PA": [120]}) == ["leito 04: campo desconhecido: vitais.PA"]


def test_campos_aposentados_dizem_o_nome_novo():
    assert erros_com(diagnostico="PAC") == ["leito 04: `diagnostico` foi renomeado para `hd` (hipóteses diagnósticas)"]
    assert erros_com_ficha(dx="PAC") == ["leito 04: `ficha.dx` foi renomeado para `ficha.hd` (hipóteses diagnósticas)"]
    assert erros_com(peso={"kg": 66}) == [
        "leito 04: `peso` saiu do formato: use os dois números `peso_kg` e `altura_cm`"
    ]


# ── tipos ────────────────────────────────────────────────────────────────────


def test_data_do_plantao_precisa_do_ano():
    assert erros_com_meta(data="01/01") == ["meta: data tem de ser dd/mm/aaaa"]


@pytest.mark.parametrize("campo", ["hd", "alergia", "nome", "dieta", "sup_o2", "evacuacao", "iniciais", "janela"])
def test_campo_de_texto_com_lista_e_erro(campo):
    assert erros_com(**{campo: ["a", "b"]}) == [f"leito 04: {campo} tem de ser texto"]


def test_numero_do_leito_e_texto():
    assert erros_com(leito=5) == ["leito 5: leito tem de ser texto"]


@pytest.mark.parametrize("campo", ["laboratorio", "terapias", "alertas", "avisos", "outros_balanco"])
def test_lista_de_textos_com_numero_e_erro(campo):
    assert erros_com(**{campo: ["a", 1]}) == [f"leito 04: {campo} tem de ser lista de textos"]


def test_texto_com_quebras_de_linha_vale_como_lista(tmp_path):
    dados = plantao_minimo()
    dados["leitos"][0]["terapias"] = "CV: a.\nATB: b."
    assert ler_plantao(gravar(tmp_path, dados)).leitos[0].terapias == ["CV: a.", "ATB: b."]
    assert erros_com(avisos="a\nb") == ["leito 04: avisos tem de ser lista de textos"]


@pytest.mark.parametrize(
    "linhas",
    [{"TGI": ["x"]}, [["SN", "Zofran 8 mg EV"]], [["", ["x"]]], [["SN"]], [["SN", [1]]]],
)
@pytest.mark.parametrize("campo", ["infusoes", "sistemas"])
def test_linha_da_prescricao_fora_do_formato(campo, linhas):
    assert erros_com_ficha(**{campo: linhas}) == [
        f'leito 04: ficha.{campo} tem de ser [["RÓTULO", ["item", …]], …] (item único também vai numa lista)'
    ]


# ── vitais e balanço ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "serie",
    [
        {"07": 90, "09": [86, 84], "11": "?", "19h": 68.5},
        [146, 126, "?", "< 20"],
        {"max": 94, "min": 71, "flag": 0},
        {"max": 36.8, "min": "?", "flag": {"< 35,5": 3}},
    ],
)
def test_vital_por_hora_em_lista_ou_agregado(tmp_path, serie):
    dados = plantao_minimo()
    dados["leitos"][0]["vitais"] = {"TAX": serie}
    vital = ler_plantao(gravar(tmp_path, dados)).leitos[0].model_dump(exclude_unset=True)["vitais"]["TAX"]
    assert vital == serie  # a célula chega como foi escrita, inclusive o "?"


@pytest.mark.parametrize(
    ("serie", "motivo"),
    [
        ("146", "tem de ser série por hora ou lista"),
        (None, "tem de ser série por hora ou lista"),
        ({"manhã": 90}, "com chave que não é hora da folha: manhã"),
        ({"07": True}, "com célula que não é número nem texto"),
        ([90, None], "com célula que não é número nem texto"),
        ({"07": [90, {}]}, "com célula que não é número nem texto"),
    ],
)
def test_serie_fora_do_formato(serie, motivo):
    assert erros_com(vitais={"FC": serie}) == [f"leito 04: vitais.FC {motivo}"]


def test_agregado_com_valor_errado():
    assert erros_com(vitais={"PAM": {"max": [90]}}) == [
        "leito 04: vitais.PAM.max com célula que não é número nem texto"
    ]
    for flag in (True, "3", {"< 65": "duas"}):
        assert erros_com(vitais={"PAM": {"flag": flag}}) == [
            "leito 04: vitais.PAM.flag tem de ser o número de vezes, ou as vezes por limiar"
        ]


def test_item_de_balanco():
    assert erros_com(ganhos=[{"nome": "soro EV", "ml": "1.000"}], perdas=[{"nome": "UF", "serie": {"07": 70}}]) == []
    assert erros_com(perdas=[{"nome": "dreno"}]) == ["leito 04: perdas[dreno] sem serie nem ml"]
    assert erros_com(perdas=[{"ml": 10}]) == ["leito 04: falta perdas[1].nome"]
    assert erros_com(perdas=[{"nome": "UF", "ml": [70]}]) == [
        "leito 04: perdas[UF].ml com célula que não é número nem texto"
    ]
    assert erros_com(ganhos="SF 500") == ["leito 04: ganhos tem de ser lista"]
    assert erros_com(perdas=[{"nome": "UF", "serie": {"x": 1}}]) == [
        "leito 04: perdas[UF].serie com chave que não é hora da folha: x"
    ]


def test_conferencia_da_enfermagem():
    assert erros_com(conferencia_enfermagem={"ganhos": "?", "bh": "1.000", "perdas": 1300, "diurese": 0}) == []
    assert erros_com(conferencia_enfermagem={"bh": [1, 2]}) == [
        "leito 04: conferencia_enfermagem.bh com célula que não é número nem texto"
    ]


# ── faixas ───────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("campo", "faixa", "dentro", "fora"),
    [
        ("peso_kg", "30-250", [30, 250, "66,5", "66.5", "?", None], [29.9, 250.1, "nan", "> 60", True, "abc"]),
        ("altura_cm", "120-230", [120, 230, "165", None], [119, 231, "?"]),
        ("horas_balanco", "1-24", [1, 24, "12", None], [0, 25, "?"]),
    ],
)
def test_faixa_dos_numeros_do_leito(campo, faixa, dentro, fora):
    for valor in dentro:
        assert erros_com(**{campo: valor}) == [], valor
    for valor in fora:
        assert erros_com(**{campo: valor}) == [f"leito 04: {campo} fora da faixa {faixa}"], valor


def test_horas_do_balanco_da_meta():
    assert erros_com_meta(horas_balanco=12) == []
    assert erros_com_meta(horas_balanco=25) == ["meta: horas_balanco fora da faixa 1-24"]


def test_numero_em_texto_chega_como_numero(tmp_path):
    dados = plantao_minimo()
    dados["leitos"][0].update(peso_kg="66,5", altura_cm=165)
    leito = ler_plantao(gravar(tmp_path, dados)).leitos[0]
    assert (leito.peso_kg, leito.altura_cm) == (66.5, 165)


def test_bomba_dentro_do_contrato():
    for campos in ({}, {"ml_h": 5}, {"ml_h": "5,5"}, {"ml_h": {"07": 4, "19": "?"}}, {"ml_h": [3, 2]}):
        assert erros_com(infusoes_continuas=bomba(**campos)) == [], campos


@pytest.mark.parametrize(
    ("campos", "erro"),
    [
        ({"ampolas": 0}, "infusoes_continuas[Hyponor].ampolas fora da faixa 0,1-50"),
        ({"ampolas": 51}, "infusoes_continuas[Hyponor].ampolas fora da faixa 0,1-50"),
        ({"diluente_ml": 1001}, "infusoes_continuas[Hyponor].diluente_ml fora da faixa 0-1.000"),
        ({"mg_por_ampola": 0}, "infusoes_continuas[Hyponor].mg_por_ampola tem de ser número maior que 0"),
        ({"ml_h": 1000}, "infusoes_continuas[Hyponor].ml_h fora da faixa 0-999"),
        ({"ml_h": {"07": 5, "09": 1000}}, "infusoes_continuas[Hyponor].ml_h fora da faixa 0-999"),
        ({"diluente_ml": None}, "infusoes_continuas[Hyponor] sem diluente_ml nem volume_final_ml"),
        ({"volume_final_ml": 250}, "infusoes_continuas[Hyponor] com diluente_ml e volume_final_ml: use um dos dois"),
    ],
)
def test_bomba_fora_do_contrato(campos, erro):
    assert erros_com(infusoes_continuas=bomba(**campos)) == [f"leito 04: {erro}"]


def test_nulo_vale_onde_o_campo_pode_faltar():
    assert erros_com_meta(horas_balanco=None) == []
    assert erros_com(conferencia_enfermagem={"bh": 100, "diurese": None}) == []
    assert erros_com(vitais={"PAS": {"max": 120, "min": None}}) == []


# ── arquivo e linha de comando ───────────────────────────────────────────────


def test_ler_plantao_recusa_com_os_erros_em_portugues(tmp_path):
    dados = plantao_minimo()
    dados["leitos"][0]["peso_kg"] = 700
    with pytest.raises(ContratoInvalido) as recusa:
        ler_plantao(gravar(tmp_path, dados))
    assert recusa.value.erros == ["leito 04: peso_kg fora da faixa 30-250"]


def test_comando_validar(tmp_path):
    comando = CliRunner()
    certo = comando.invoke(app, ["validar", str(gravar(tmp_path, plantao_minimo()))])
    aviso = "aviso: leito 04: 0 pendência(s) na ficha (o combinado é de 3 a 7)\n"
    assert (certo.exit_code, certo.output) == (0, aviso + "Validação: OK\n")

    dados = plantao_minimo()
    del dados["meta"]["turno"]
    recusado = comando.invoke(app, ["validar", str(gravar(tmp_path, dados))])
    assert (recusado.exit_code, recusado.output) == (2, "meta: falta turno\n")


def test_comando_validar_com_arquivo_que_nao_e_json(tmp_path):
    arquivo = tmp_path / "plantao.json"
    arquivo.write_text('{"meta": ', encoding="utf-8")
    resultado = CliRunner().invoke(app, ["validar", str(arquivo)])
    assert resultado.exit_code == 2
    assert resultado.output.startswith("o arquivo não é um JSON válido")
