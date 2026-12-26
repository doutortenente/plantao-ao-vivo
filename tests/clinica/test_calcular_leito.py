"""As contas de um leito juntas (células da grade, peso, débito, ClCr, bombas e avisos) e a contagem dos dias."""

import pytest
from leito_minimo import FICHA, leito_minimo, meta_minima

from plantao.clinica.calcular_leito import CelulaDoVital, calcular_leito, preparar_plantao
from plantao.contrato_do_plantao import Plantao
from plantao.evolucao.texto_da_evolucao import secoes_do_leito

FOLHA = ("07", "09", "11", "13", "15", "17", "19", "21", "23", "01", "03", "05")
DE_07_A_18 = [f"{hora:02d}" for hora in range(7, 19)]
RECORTE_DE_12_H = {"janela": "07 - 19 h", "recorte": "07 - 19 h", "horas_balanco": 12}

# Contas à mão: diurese 300 ml em 12 h e 66 kg = 0,38 ml/kg/h (KDIGO 2); Cockcroft-Gault
# (140 - 90) x 66 / (72 x 1,5) x 0,85 = 26 ml/min; peso predito 45,5 + 0,91 x 0,6 = 46 kg, VC 276 - 368 ml.
EM_VM_COM_BOMBAS = {
    "idade_sexo": "90F",
    "sup_o2": "VM em PCV, PEEP 6, FiO2 30%",
    "peso_kg": 66,
    "altura_cm": 153,
    "ganhos": [{"nome": "noradrenalina", "serie": {hora: 3 if int(hora) < 16 else 2 for hora in DE_07_A_18}}],
    "perdas": [{"nome": "diurese (SVD)", "serie": {"09": 100, "15": 200}}],
    "infusoes_continuas": [
        {"droga": "fentanil", "ampolas": 5, "diluente_ml": 0, "ml_h": 1},
        {"droga": "Hyponor", "ampolas": 4, "diluente_ml": 234},
    ],
    "laboratorio": ["UR: 75,3 -> 84,4 mg/dl | CR: 1,4 -> 1,5 mg/dl"],
}


def calcular(meta=RECORTE_DE_12_H, **campos):
    return calcular_leito(leito_minimo(**campos), meta_minima(**meta))


def tem_aviso(calculado, *trechos):
    return any(all(trecho in aviso for trecho in trechos) for aviso in calculado.avisos)


# ── células da grade ─────────────────────────────────────────────────────────


def test_celulas_dos_vitais_na_ordem_da_folha_e_sem_colchete():
    vitais = calcular(vitais={"Dx": [140, 212], "PAS": [132, 88]}).celulas.vitais
    assert list(vitais.items()) == [
        ("PAS", CelulaDoVital("132 - 88", ["1x < 90"])),
        ("Dx", CelulaDoVital("212 / 140", ["1x > 180"])),
    ]


def test_celulas_do_balanco():
    calculado = calcular(
        evacuacao=" ausente ",
        ganhos=[{"nome": "soro EV", "ml": 1900}],
        perdas=[{"nome": "resíduo gástrico", "ml": 50}, {"nome": "diurese", "ml": 1450}],
    )
    assert calculado.celulas.balanco == [
        ("Evacuação", "ausente"),
        ("Diurese", "1.450 ml"),
        ("Resíduo gástrico", "50 ml"),
        ("BH", "+400 ml"),
    ]


def test_pontuacao_no_nome_da_perda_e_na_evacuacao():
    calculado = calcular(
        evacuacao="2x [melena]",
        ganhos=[{"nome": "soro EV", "ml": 1000}],
        perdas=[{"nome": "dreno | tórax", "ml": 200}, {"nome": "dreno: tórax", "ml": 400}],
    )
    assert calculado.celulas.balanco == [
        ("Evacuação", "2x [melena]"),
        ("Dreno | tórax", "200 ml"),
        ("Dreno: tórax", "400 ml"),
        ("BH", "+400 ml"),
    ]


def test_texto_livre_nao_cria_nem_apaga_celula():
    leito = leito_minimo(
        dieta="SNE | água: 200 ml 6/6 h",
        vitais={"SpO2": [96, 95]},
        sup_o2="cateter | FC: 3 L/min",
        ganhos=[{"nome": "soro EV", "ml": 500}],
        perdas=[{"nome": "diurese", "ml": 100}],
        outros_balanco=["PVC: 8 | SF 0,9%: 20 ml/h", "BH: + 400 ml"],
    )
    calculado = calcular_leito(leito, meta_minima(**RECORTE_DE_12_H))
    assert calculado.celulas.vitais == {"SpO2": CelulaDoVital("96 - 95", [])}
    assert calculado.celulas.balanco == [("Diurese", "100 ml"), ("BH", "+400 ml")]
    _, linhas = secoes_do_leito(leito, calculado)[0]  # na evolução, o texto continua inteiro
    assert {
        "Dieta: SNE | água: 200 ml 6/6 h",
        "PVC: 8 | SF 0,9%: 20 ml/h",
        "SpO2: 96 - 95 % (cateter | FC: 3 L/min)",
    } <= set(linhas)


def test_sem_folha_de_balanco_nao_ha_bh():
    assert calcular(evacuacao="2x").celulas.balanco == [("Evacuação", "2x")]


# ── peso, débito, ClCr e bombas ──────────────────────────────────────────────


@pytest.mark.parametrize(
    ("campos", "esperado"),
    [
        ({"peso_kg": 72.5, "altura_cm": 172}, ("72,5 kg", "172 cm")),
        ({"peso_kg": "66,5"}, ("66,5 kg", "?")),
        ({"altura_cm": 165}, ("?", "165 cm")),
        ({"peso_kg": "?"}, ("?", "?")),
        ({}, ("?", "?")),
    ],
)
def test_peso_e_altura_do_cabecalho_da_ficha(campos, esperado):
    assert calcular(**campos).peso_altura == esperado


def test_contas_que_dependem_do_peso():
    calculado = calcular(**EM_VM_COM_BOMBAS)
    assert calculado.pp == pytest.approx(46.046)
    assert calculado.vc == (276, 368)
    assert calculado.debito.linha == "Débito urinário: 0,38 ml/kg/h em 12 h [KDIGO 2 pelo débito]"
    assert calculado.clcr == 26
    assert tem_aviso(calculado, "creatinina em ascensão (1,4 => 1,5)")


def test_bombas_saem_na_ordem_dva_sedacao():
    assert [bomba.grupo for bomba in calcular(**EM_VM_COM_BOMBAS).infusoes] == ["DVA", "SEDAÇÃO"]


def test_sem_peso_nada_por_kg():
    calculado = calcular(**EM_VM_COM_BOMBAS | {"peso_kg": None})
    assert (calculado.peso, calculado.pp, calculado.vc, calculado.debito, calculado.clcr) == (None,) * 5
    assert tem_aviso(calculado, "sem peso")


def test_sem_vm_nao_ha_vc_alvo():
    calculado = calcular(**EM_VM_COM_BOMBAS | {"sup_o2": "AA"})
    assert calculado.vc is None and calculado.pp


def test_em_vm_sem_altura_avisa():
    calculado = calcular(**EM_VM_COM_BOMBAS | {"altura_cm": None})
    assert calculado.vc is None
    assert tem_aviso(calculado, "em VM sem `altura_cm`")


def test_sexo_ilegivel_nao_calcula_peso_predito_nem_clcr():
    calculado = calcular(**EM_VM_COM_BOMBAS | {"idade_sexo": "90 anos"})
    assert (calculado.pp, calculado.vc, calculado.clcr) == (None, None, None)
    assert tem_aviso(calculado, "`idade_sexo` fora do formato")


def test_em_trs_sem_clcr_e_sem_kdigo():
    perdas = [*EM_VM_COM_BOMBAS["perdas"], {"nome": "UF (CVVHDF)", "ml": 800}]
    calculado = calcular(**EM_VM_COM_BOMBAS | {"perdas": perdas})
    assert calculado.clcr is None and calculado.debito.kdigo is None
    assert tem_aviso(calculado, "TRS", "Cockcroft")


def test_obesidade_avisa_que_cockcroft_superestima():
    assert tem_aviso(calcular(**EM_VM_COM_BOMBAS | {"peso_kg": 90}), "IMC 38", "superestima")


def test_droga_fora_da_tabela_vira_aviso():
    amiodarona = {"droga": "amiodarona", "ampolas": 6, "diluente_ml": 232, "ml_h": 10}
    calculado = calcular(peso_kg=66, infusoes_continuas=[amiodarona])
    assert calculado.infusoes == []
    assert tem_aviso(calculado, '"amiodarona" fora da tabela')


# ── janela e avisos ──────────────────────────────────────────────────────────


def test_vitais_completos_e_balanco_parcial():  # 28/11/2026
    calculado = calcular({}, **EM_VM_COM_BOMBAS | {"vitais": {"PAM": dict.fromkeys(FOLHA, 81)}})
    assert (calculado.janela, calculado.janela_balanco) == ("24 h", "07 - 19 h")
    assert calculado.debito.horas == 12


def test_ordem_dos_avisos():
    calculado = calcular(
        {},
        avisos=["aviso do JSON"],
        vitais={"PAS": [120, "?"]},
        ganhos=[{"nome": "lote", "ml": 10}],
        conferencia_enfermagem={"bh": 100},
        infusoes_continuas=[{"droga": "amiodarona", "ampolas": 6, "diluente_ml": 232}],
    )
    comecos = (
        "ALERTA: sem profilaxia de TEV",
        "aviso do JSON",
        "séries sem hora",
        "PAS: 1 aferição",
        "'lote' fora do dicionário",
        "CONFERÊNCIA — BH",
        "`infusoes_continuas`",
    )
    assert [aviso[: len(comeco)] for aviso, comeco in zip(calculado.avisos, comecos, strict=True)] == list(comecos)


def test_alerta_de_alergia_sai_no_topo_dos_avisos():
    ficha = FICHA | {"sistemas": [["ANALGESIA", ["Novalgina (dipirona) 1 g EV"]]]}
    calculado = calcular(alergia="Dipirona", avisos=["aviso do JSON"], ficha=ficha)
    assert calculado.avisos[0].startswith("ALERTA: alergia")
    assert "aviso do JSON" in calculado.avisos[1:]


# ── dias de ATB e de UTI no plantão ──────────────────────────────────────────


def plantao(*leitos, data="01/01/2026"):
    return Plantao(meta=meta_minima(data=data), leitos=list(leitos) or [leito_minimo()])


def test_dia_de_uti_pela_admissao_sem_mexer_no_original():
    cru = plantao(
        leito_minimo(leito="1", dia_uti=None, admissao_uti="01/01/2026"),
        leito_minimo(leito="2", dia_uti="D5 UTI (DH 9)", admissao_uti="30/12"),
    )
    antes = cru.model_copy(deep=True)
    preparado, avisos = preparar_plantao(cru)
    assert [leito.dia_uti for leito in preparado.leitos] == ["D1 UTI", "D3 UTI (DH 9)"]
    assert list(map(str, avisos)) == ["L2: dia de UTI estava D5, a conta dá D3 (admissão = D1) — corrigido"]
    assert cru == antes


def test_copia_nao_divide_listas_com_o_original():
    cru = plantao(leito_minimo(vitais={"PAS": [120]}))
    preparar_plantao(cru)[0].leitos[0].vitais["PAS"].append(90)
    assert cru.leitos[0].vitais["PAS"] == [120]


@pytest.mark.parametrize("campo", ["terapias", "conduta", "evolucao", "impressao"])
def test_d_contado_nos_textos_do_leito(campo):
    preparado, avisos = preparar_plantao(plantao(leito_minimo(**{campo: "Dieta.\nMeronem (D?, I: 30/12)."})))
    assert getattr(preparado.leitos[0], campo) == ["Dieta.", "Meronem (D2, I: 30/12)."]
    assert avisos == []


def test_d_contado_na_ficha_menos_no_bloco_de_suspensos():
    ficha = FICHA | {
        "infusoes": [["ATB", ["Tazocin (D?, I: 30/12)"]]],
        "sistemas": [["SUSPENSOS", ["Azitromicina (D1, I: 30/12)"]]],
        "vigiar": ["Tazocin (D3, I: 30/12): completar 7 dias"],
    }
    preparado, avisos = preparar_plantao(plantao(leito_minimo(ficha=ficha)))
    contada = preparado.leitos[0].ficha
    assert contada.infusoes == [("ATB", ["Tazocin (D2, I: 30/12)"])]
    assert contada.sistemas == [("SUSPENSOS", ["Azitromicina (D1, I: 30/12)"])]
    assert contada.vigiar == ["Tazocin (D2, I: 30/12): completar 7 dias"]
    assert list(map(str, avisos)) == ["L99: ATB: estava D3, a conta dá D2 (início 30/12 = D0) — corrigido (ficha)"]


def test_d_solto_confere_com_a_conta_feita_em_outro_campo():
    ficha = FICHA | {"infusoes": [["ATB", ["Tazocin (D?, I: 30/12)"]]]}
    _, avisos = preparar_plantao(plantao(leito_minimo(ficha=ficha, conduta=["- Mantido Tazocin (D3)."])))
    assert len(avisos) == 1
    aviso = str(avisos[0])
    assert aviso.startswith("L99: `conduta` tem") and "Tazocin (D3)" in aviso and "D2" in aviso


def test_aviso_repetido_sai_uma_vez():
    linha = "Tazocin (D3, I: 30/12)"
    _, avisos = preparar_plantao(plantao(leito_minimo(terapias=[linha], conduta=[linha])))
    assert len(avisos) == 1


def test_data_do_plantao_que_nao_existe():
    leito = leito_minimo(admissao_uti="30/12", terapias=["Tazocin (D?, I: 30/12)"])
    preparado, avisos = preparar_plantao(plantao(leito, data="31/02/2026"))
    assert preparado.leitos[0].terapias == ["Tazocin (D?, I: 30/12)"]
    assert str(avisos[0]).startswith('meta.data "31/02/2026" fora do formato')
    assert ['"D?" não calculado' in aviso.texto for aviso in avisos] == [False, True]


def test_preparar_de_novo_devolve_o_mesmo_plantao_com_os_mesmos_avisos():
    errado = leito_minimo(terapias=["Ceftriaxona (D9, I: 30/12)"], admissao_uti="30/12/2025", dia_uti="D9 UTI")
    preparado, avisos = preparar_plantao(plantao(errado))
    assert len(avisos) == 2
    assert preparar_plantao(preparado) == (preparado, avisos)
    assert preparar_plantao(preparado.model_copy(deep=True)) == (preparado, avisos)


def test_avisos_dos_dias_nao_entram_no_json_gravado():
    cru = plantao(leito_minimo(dia_uti=None, admissao_uti="01/01/2026"))
    gravado, original = preparar_plantao(cru)[0].model_dump(), cru.model_dump()
    original["leitos"][0]["dia_uti"] = "D1 UTI"
    assert gravado == original


def test_json_do_plantao_preparado_e_aceito_de_novo():
    leito = leito_minimo(
        vitais={"PAS": {"max": 120}},
        perdas=[{"nome": "diurese", "ml": 100}],
        conferencia_enfermagem={"bh": -100},
        infusoes_continuas=[{"droga": "Hyponor", "ampolas": 4, "diluente_ml": 234}],
        ficha=FICHA | {"infusoes": [["ATB", ["Tazocin (D?, I: 30/12)"]]]},
    )
    gravado = preparar_plantao(plantao(leito))[0].model_dump()
    assert Plantao.model_validate(gravado).model_dump() == gravado
