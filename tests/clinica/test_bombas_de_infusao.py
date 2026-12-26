"""Drogas em bomba. O gabarito das doses é o autoteste do app calculadoras-uti, conferido com a planilha dele."""

import pytest

from plantao.clinica.bombas_de_infusao import (
    GRUPOS,
    TABELA,
    achar,
    concentracao,
    dose,
    drogas_mencionadas,
    linha_da_bomba,
    vazoes,
    volume_final,
)
from plantao.contrato_do_plantao import InfusaoContinua, ItemDeBalanco

NORA = {"droga": "noradrenalina", "ampolas": 4, "diluente_ml": 234}  # 16 mg/250 ml = 64 mcg/ml
VASOPRESSINA = {"droga": "vasopressina", "ampolas": 2, "volume_final_ml": 100}


def linha(peso_kg=66, ganhos=(), **infusao):
    itens = [ItemDeBalanco.model_validate(ganho) for ganho in ganhos]
    return linha_da_bomba(InfusaoContinua.model_validate(infusao), peso_kg, itens)


def bolsa(nome, ampolas, **campos):
    return achar(nome), InfusaoContinua.model_validate({"droga": nome, "ampolas": ampolas} | campos)


# ── tabela ───────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("nome", "ampolas", "volume_final_ml", "ml_h", "peso_kg", "esperada"),  # volume final 0 = puro
    [
        ("noradrenalina", 8, 250, 5, 69, 0.15458937198067632),
        ("vasopressina", 2, 100, 6, 1, 0.04),
        ("adrenalina", 16, 250, 10, 120, 0.08888888888888888),
        ("dobutamina", 4, 250, 6, 80, 5),
        ("nitroprussiato", 1, 250, 12, 75, 0.5333333333333333),
        ("nitroglicerina", 1, 250, 6, 1, 20),
        ("fentanil", 5, 0, 1, 1, 50),
        ("midazolam", 3, 150, 10, 80, 0.125),
        ("propofol", 5, 0, 13, 40, 54.166666666666664),
        ("cetamina", 1, 100, 5, 25, 0.2),
        ("dexmedetomidina", 2, 100, 20, 54, 1.4814814814814814),
        ("morfina", 5, 100, 1, 1, 0.5),
        ("rocuronio", 5, 250, 70, 130, 8.974358974358974),
        ("milrinone", 1, 100, 15.75, 75, 0.35),
        ("dopamina", 5, 250, 6.75, 75, 1.5),
    ],
)
def test_dose_igual_a_do_app(nome, ampolas, volume_final_ml, ml_h, peso_kg, esperada):
    droga, infusao = bolsa(nome, ampolas, volume_final_ml=volume_final_ml)
    assert dose(droga, concentracao(droga, infusao), ml_h, peso_kg) == pytest.approx(esperada, abs=1e-9)


@pytest.mark.parametrize(
    ("escrito", "identificador"),
    [("Hyponor", "noradrenalina"), ("NORADRENALINA", "noradrenalina"), ("Dormonid", "midazolam"),
     ("precedex", "dexmedetomidina"), ("Rocurônio", "rocuronio"), ("dobuta", "dobutamina")],
)  # fmt: skip
def test_achar_por_generico_marca_ou_abreviacao(escrito, identificador):
    assert achar(escrito).identificador == identificador


@pytest.mark.parametrize("escrito", ["amiodarona", "dexametasona", ""])
def test_droga_fora_da_tabela(escrito):
    assert achar(escrito) is None
    assert linha(droga=escrito, ampolas=6, diluente_ml=232, ml_h=10) is None


def test_nenhum_nome_serve_a_duas_drogas():
    nomes = [nome for droga in TABELA for nome in droga.nomes]
    assert len(nomes) == len(set(nomes))
    assert {droga.grupo for droga in TABELA} == set(GRUPOS)


@pytest.mark.parametrize(
    ("texto", "identificadores"),
    [
        ("Hyponor (noradrenalina) 16 mg + SG 5% 234 ml", ["noradrenalina"]),
        ("Dormonid 150 mg · Fentanil 5 amp puro", ["fentanil", "midazolam"]),
        ("Dexametasona 4 mg EV; Isoproterenol 1 mg", []),
    ],
)
def test_drogas_citadas_num_texto(texto, identificadores):
    assert [droga.identificador for droga in drogas_mencionadas(texto)] == identificadores


# ── diluição ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("nome", "ampolas", "campos", "volume", "por_ml"),
    [
        ("noradrenalina", 4, {"diluente_ml": 234}, 250, 64),  # o volume final soma o das ampolas
        ("dobutamina", 4, {"diluente_ml": 170}, 250, 4000),
        ("midazolam", 3, {"diluente_ml": 120}, 150, 1),
        ("fentanil", 5, {"diluente_ml": 0}, 50, 50),
        ("fentanil", 5, {"volume_final_ml": 0}, 50, 50),
        ("midazolam", 10, {"diluente_ml": 120, "mg_por_ampola": 15, "ml_por_ampola": 3}, 150, 1),
    ],
)
def test_diluicao_da_prescricao(nome, ampolas, campos, volume, por_ml):
    droga, infusao = bolsa(nome, ampolas, **campos)
    assert volume_final(droga, infusao) == volume
    assert concentracao(droga, infusao) == pytest.approx(por_ml)


# ── vazão ────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("ml_h", "sequencia"),
    [
        ({"07": 3, "09": 3, "16": 2, "17": 2}, [3, 2]),
        ({"01": 7, "19": 5, "23": 7, "05": 4}, [5, 7, 4]),  # 19 h vem antes da 01 h
        ([3, 3, 2, 3], [3, 2, 3]),
        (5, [5]),
        (["2,5"], [2.5]),
    ],
)
def test_vazao_so_onde_muda_na_ordem_da_folha(ml_h, sequencia):
    assert vazoes(ml_h) == (sequencia, [])


def test_vazao_ilegivel_fica_fora_e_avisa():
    assert vazoes({"07": 3, "09": "?", "11": "< 2", "13": 2}) == (
        [3, 2],
        ["2 célula(s) de vazão ilegível(is), fora da sequência"],
    )


# ── linha da evolução e da ficha ─────────────────────────────────────────────


def test_noradrenalina_3_para_2_ml_h():
    # 3 x 64 / 66 / 60 = 0,048; 2 x 64 / 66 / 60 = 0,032
    calculada = linha(**NORA, ml_h={"07": 3, "15": 3, "16": 2, "18": 2})
    assert calculada.evolucao == "Noradrenalina: 16 mg/250 ml (64 mcg/ml), 3 => 2 ml/h (0,05 => 0,03 mcg/kg/min)"
    assert calculada.ficha == "Noradrenalina 16 mg/250 ml · 2 ml/h · 0,03 mcg/kg/min"
    assert (calculada.grupo, calculada.doses, calculada.avisos) == ("DVA", [0.05, 0.03], [])


@pytest.mark.parametrize(
    ("escrito", "na_ficha"), [("Dobutrex", "Dobutrex"), ("dobutrex", "Dobutrex"), ("dobuta", "Dobutamina")]
)
def test_ficha_leva_a_marca_da_prescricao_e_a_evolucao_o_generico(escrito, na_ficha):
    calculada = linha(droga=escrito, ampolas=4, diluente_ml=170, ml_h=5)
    assert calculada.evolucao == "Dobutamina: 1.000 mg/250 ml (4.000 mcg/ml), 5 ml/h (5,05 mcg/kg/min)"
    assert calculada.ficha == f"{na_ficha} 1.000 mg/250 ml · 5 ml/h · 5,05 mcg/kg/min"


def test_sedacao():
    midazolam = linha(droga="midazolam", ampolas=3, diluente_ml=120, ml_h=4)
    fentanil = linha(droga="fentanil", ampolas=5, diluente_ml=0, ml_h=1)
    assert midazolam.evolucao == "Midazolam: 150 mg/150 ml (1 mg/ml), 4 ml/h (0,06 mg/kg/h)"
    assert fentanil.evolucao == "Fentanil: 2,5 mg/50 ml (50 mcg/ml), 1 ml/h (50 mcg/h)"
    assert midazolam.grupo == "SEDAÇÃO"


def test_sem_peso_nao_calcula_dose_por_kg():
    calculada = linha(peso_kg=None, **NORA, ml_h=2)
    assert calculada.evolucao == "Noradrenalina: 16 mg/250 ml (64 mcg/ml), 2 ml/h"
    assert calculada.ficha == "Noradrenalina 16 mg/250 ml · 2 ml/h"
    assert calculada.avisos == ["Noradrenalina: sem peso, dose por kg não calculada"]


def test_droga_que_nao_e_por_kg_calcula_sem_peso():
    calculada = linha(peso_kg=None, **VASOPRESSINA, ml_h=6)
    assert calculada.evolucao == "Vasopressina: 40 UI/100 ml (0,4 UI/ml), 6 ml/h (0,04 UI/min)"
    assert calculada.avisos == []


def test_sem_vazao_na_folha():
    calculada = linha(**NORA)
    assert calculada.evolucao == "Noradrenalina: 16 mg/250 ml (64 mcg/ml), sem vazão na folha"
    assert calculada.ficha == "Noradrenalina 16 mg/250 ml · sem vazão na folha"
    assert calculada.avisos == [
        "Noradrenalina: sem vazão na folha (nem `ml_h` nem série no balanço): dose não calculada"
    ]


def test_vazao_sai_da_serie_do_balanco_com_o_nome_da_droga():
    ganhos = [
        {"nome": "Nora", "ml": 60},
        {"nome": "dieta SNE", "serie": {"07": 40}},
        {"nome": "Nora", "serie": {"07": 3, "16": 2}},
    ]
    assert ", 3 => 2 ml/h" in linha(ganhos=ganhos, **NORA).evolucao


def test_ml_h_diferente_da_folha_avisa():
    ganhos = [{"nome": "noradrenalina", "serie": {"07": 3, "16": 2}}]
    assert linha(ganhos=ganhos, **NORA, ml_h={"07": 3, "16": 2}).avisos == []
    difere = linha(ganhos=ganhos, **NORA, ml_h=5)
    assert ", 5 ml/h" in difere.evolucao
    assert difere.avisos == [
        "Noradrenalina: `ml_h` (5 ml/h) diferente da série do balanço (3 => 2 ml/h): a dose saiu do `ml_h`, conferir"
    ]


# ── teto ─────────────────────────────────────────────────────────────────────


def test_acima_do_teto_e_alerta():
    # 70 ml/h x 64 mcg/ml / 66 kg / 60 = 1,13 mcg/kg/min
    assert linha(**NORA, ml_h=70).avisos == [
        "ALERTA: Noradrenalina 1,13 mcg/kg/min acima do teto de 1 (definido por você): conferir diluição e vazão"
    ]


def test_no_teto_nao_alerta():
    assert linha(**NORA, ml_h=61.875).avisos == []  # 1,00 mcg/kg/min


def test_nitroprussiato_acima_de_2_e_alerta_antes_do_teto():
    # 200 mcg/ml x 60 ml/h / 75 kg / 60 = 2,67 (teto 10)
    assert linha(peso_kg=75, droga="nitroprussiato", ampolas=1, volume_final_ml=250, ml_h=60).avisos == [
        "ALERTA: Nitroprussiato 2,67 mcg/kg/min: acima de 2 mcg/kg/min o cianeto passa da depuração"
    ]


def test_vasopressina_de_resgate_e_aviso_e_acima_do_teto_e_alerta():
    resgate = linha(**VASOPRESSINA, ml_h=7.5)  # 0,05 UI/min
    teto = linha(**VASOPRESSINA, ml_h=12)  # 0,08 UI/min
    assert resgate.avisos == ["Vasopressina 0,05 UI/min: acima de 0,04 UI/min é terapia de resgate"]
    assert teto.avisos == ["ALERTA: Vasopressina 0,08 UI/min acima do teto de 0,07 (bula): conferir diluição e vazão"]
