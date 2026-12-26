"""Texto da evolução: cabeçalho, título pela janela real, bloco de vitais e balanço, exame físico, plano e avisos."""

import pytest
from clinica.leito_minimo import leito_minimo, meta_minima

from plantao.clinica.calcular_leito import calcular_leito, preparar_plantao
from plantao.contrato_do_plantao import Plantao
from plantao.evolucao.texto_da_evolucao import (
    compactar,
    conduta_limpa,
    exame_limpo,
    secoes_do_leito,
    texto_do_leito,
    texto_do_plantao,
)

FOLHA = ("07", "09", "11", "13", "15", "17", "19", "21", "23", "01", "03", "05")
DIETA_DE_07_A_18 = [{"nome": "dieta SNE", "serie": {f"{hora:02d}": 40 for hora in range(7, 19)}}]
EM_VM_COM_BOMBA = {
    "idade_sexo": "90F",
    "sup_o2": "VM em PCV",
    "peso_kg": 66,
    "altura_cm": 153,
    "dieta": "SNE 40 ml/h",
    "evacuacao": "2x",
    "vitais": {"PAM": [81]},
    "ganhos": [{"nome": "dieta SNE", "ml": 480}],
    "perdas": [{"nome": "diurese (SVD)", "ml": 300}, {"nome": "dreno", "ml": 397.5}],
    "infusoes_continuas": [{"droga": "Hyponor", "ampolas": 4, "diluente_ml": 234, "ml_h": [3, 2]}],
    "outros_balanco": ["PVC: 8"],
    "laboratorio": ["CR: 1,50 mg/dl"],
}
RECORTE_DE_12_H = {"janela": "07 - 19 h", "recorte": "07 - 19 h", "horas_balanco": 12}


def secoes(meta=None, **campos):
    leito = leito_minimo(**campos)
    return secoes_do_leito(leito, calcular_leito(leito, meta_minima(**meta or {})))


def bloco(meta=None, **campos):
    return secoes(meta, **campos)[0][1]


def plantao(*leitos):
    return Plantao(meta=meta_minima(), leitos=list(leitos))


# ── título: a janela que a folha cobre ───────────────────────────────────────


@pytest.mark.parametrize(
    ("horas", "campos", "titulo"),
    [
        (FOLHA, {}, "Sinais vitais + balanço 24 h:"),
        (FOLHA[6:], {}, "Sinais vitais + balanço 19 - 05 h:"),
        (FOLHA[:8], {"ganhos": DIETA_DE_07_A_18}, "Sinais vitais 07 - 21 h + balanço 07 - 19 h:"),
        ((), {"ganhos": DIETA_DE_07_A_18}, "Balanço 07 - 19 h:"),
        ((), {}, "Sinais vitais + balanço 24 h:"),
    ],
)
def test_titulo_do_primeiro_bloco(horas, campos, titulo):
    vitais = {"PAS": dict.fromkeys(horas, 100)} if horas else {}
    assert secoes(vitais=vitais, **campos)[0][0] == titulo


# ── bloco de sinais vitais e balanço ─────────────────────────────────────────


def test_vitais_com_unidade_suporte_e_flags():
    linhas = bloco(sup_o2="AA", vitais={"PAD": [60, 49, 47], "SpO2": [96, 91, "?"], "Dx": [120, "< 20", 250]})
    assert linhas == [
        "PAD: 60 - 47 mmHg [2x < 50]",
        "SpO2: 96 - 91 % (AA) [1x < 92]",
        "Dx: 250 / 120 / < 20 mg/dl [1x > 180] [1x < 70]",
    ]


@pytest.mark.parametrize("suporte", ["VM por TQT, PCV, PEEP 7", "CNAF FiO2 40 % · VNI às 11 e 17 h"])
@pytest.mark.parametrize("vitais", [{"SpO2": [95, 97], "Dx": [140]}, {"SpO2": [95, 97]}])
def test_vm_e_vni_em_linha_propria_depois_dos_vitais(suporte, vitais):
    linhas = bloco(sup_o2=suporte, vitais=vitais)
    assert linhas[0] == "SpO2: 97 - 95 %"
    assert linhas[-1] == f"Sup O2: {suporte}"


def test_ordem_e_texto_do_bloco():
    assert bloco(RECORTE_DE_12_H, **EM_VM_COM_BOMBA) == [
        "PAM: 81 - 81 mmHg",
        "Sup O2: VM em PCV",
        "Peso: 66 kg | Altura: 153 cm | Peso predito: 46 kg (VC 6 - 8 ml/kg: 276 - 368 ml)",
        "Dieta: SNE 40 ml/h",
        "Evacuação: 2x",
        "Diurese: 300 ml",
        "Débito urinário: 0,38 ml/kg/h em 12 h [KDIGO 2 pelo débito]",
        "Dreno: 397,5 ml",
        "Noradrenalina: 16 mg/250 ml (64 mcg/ml), 3 => 2 ml/h (0,05 => 0,03 mcg/kg/min)",
        "PVC: 8",
        "BH: - 217,5 ml",
    ]


def test_sem_vm_so_peso_e_altura():
    assert "Peso: 66 kg | Altura: 153 cm" in bloco(**EM_VM_COM_BOMBA | {"sup_o2": "AA"})


def test_rodape_divergente_nao_entra_no_bloco():
    linhas = bloco(perdas=[{"nome": "UF", "serie": [70] * 4 + [80] * 8}], conferencia_enfermagem={"perdas": 960})
    assert linhas == ["UF: 920 ml", "BH: - 920 ml"]


def test_compactar_poe_o_debito_na_linha_da_diurese():
    linhas = ["PAS: 120 - 100 mmHg", " ", "Diurese: 1.200 ml", "Débito urinário: 1,37 ml/kg/h em 12 h", " BH: + 232 ml"]
    assert compactar(linhas) == [
        "PAS: 120 - 100 mmHg",
        "Diurese: 1.200 ml | Débito urinário: 1,37 ml/kg/h em 12 h",
        "BH: + 232 ml",
    ]


# ── outras seções ────────────────────────────────────────────────────────────


def test_secoes_na_ordem_e_eventos_sempre_presente():
    preenchidas = secoes(
        conduta=["1. Resp: CNAF."],
        impressao=["SARA."],
        exame_fisico=["- Geral: corado"],
        laboratorio=["HB: 14,60 g/dl"],
        terapias=["CV: Carvedilol."],
    )
    assert preenchidas[1:] == [
        ("Laboratório:", ["HB: 14,6 g/dl"]),
        ("Exame físico:", ["- Geral: corado."]),
        ("Evolução / Eventos 24 h:", []),
        ("Impressão / Problemas ativos:", ["1. SARA."]),
        ("Plano terapêutico e Condutas:", ["1. Resp: CNAF."]),
    ]


def test_clcr_fecha_o_laboratorio():
    laboratorio = dict(secoes(**EM_VM_COM_BOMBA))["Laboratório:"]
    assert laboratorio == ["CR: 1,5 mg/dl", "CLCR (Cockcroft-Gault): 26 ml/min"]


def test_impressao_ja_numerada_fica_como_veio():
    impressao = dict(secoes(impressao=["1. SARA.", "Choque."]))["Impressão / Problemas ativos:"]
    assert impressao == ["1. SARA.", "2. Choque."]


@pytest.mark.parametrize(
    ("escrito", "limpo"),
    [
        (
            "- ACV:  RCR em 2T,\tBCNF sem sopros//Perfusão periférica preservada",
            "- ACV: RCR em 2T, BCNF sem sopros // Perfusão periférica preservada.",
        ),
        ("Neurológico: ECG 15, sem déficits focais.", "Neurológico: ECG 15, sem déficits focais."),
        ("corado, hidratado", "corado, hidratado."),
        ("- Abdome:", "- Abdome:"),
        ("  ", ""),
    ],
)
def test_exame_limpo(escrito, limpo):
    assert exame_limpo(escrito) == limpo


@pytest.mark.parametrize(
    ("escrita", "limpa"),
    [
        (
            ["2. Neuropsíquico: medidas para delirium; estímulo à sedestação."],
            ["2. Neuropsíquico:", "- Medidas para delirium;", "- Estímulo à sedestação."],
        ),
        (["3. Infeccioso: mantido Rocefin (D10; I: 25/11)."], ["3. Infeccioso: mantido Rocefin (D10; I: 25/11)."]),
        (
            ["1. Respiratório:", "- Fisioterapia intensificada; desmame de BiPAP;"],
            ["1. Respiratório:", "- Fisioterapia intensificada;", "- Desmame de BiPAP;"],
        ),
        (["- Dieta; água."], ["- Dieta;", "- Água."]),
        (
            ["5. Profilaxias: TEV: Clexane 40 mg SC 1x/dia; LAMG: Pantozol 40 mg EV; cabeceira 30º."],
            ["5. Profilaxias: TEV: Clexane 40 mg SC 1x/dia; LAMG: Pantozol 40 mg EV; cabeceira 30º."],
        ),
        (
            ["5. Profilaxias:", "- Enoxaparina 40 mg SC; pantoprazol 40 mg EV.", "6. Renal: diurético; peso diário."],
            [
                "5. Profilaxias:",
                "- Enoxaparina 40 mg SC; pantoprazol 40 mg EV.",
                "6. Renal:",
                "- Diurético;",
                "- Peso diário.",
            ],
        ),
    ],
)
def test_conduta_limpa(escrita, limpa):
    assert conduta_limpa(escrita) == limpa


# ── leito e plantão ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("campos", "cabecalho"),
    [
        ({}, "LEITO 99 — Paciente — D2 UTI — 01/01/2026 noturno"),
        ({"iniciais": "PT", "turno": "diurno"}, "LEITO 99 — Paciente (PT) — D2 UTI — 01/01/2026 diurno"),
        (
            {"dia_uti": None, "admissao_uti": "?", "dia_internacao": "5º"},
            "LEITO 99 — Paciente — DH 5º — 01/01/2026 noturno",
        ),
    ],
)
def test_cabecalho(campos, cabecalho):
    leito, meta = leito_minimo(**campos), meta_minima()
    assert texto_do_leito(leito, meta, calcular_leito(leito, meta)).splitlines()[0] == cabecalho


def test_texto_do_plantao_inteiro():
    primeiro = leito_minimo(leito="01", vitais={"FC": [80]}, evolucao=["Sem intercorrências."])
    texto, _ = texto_do_plantao(plantao(primeiro, leito_minimo(leito="02")))
    assert texto == (
        "LEITO 01 — Paciente — D2 UTI — 01/01/2026 noturno\n"
        "\n"
        "Sinais vitais + balanço 24 h:\n"
        "FC: 80 - 80 bpm\n"
        "\n"
        "Evolução / Eventos 24 h:\n"
        "Sem intercorrências.\n"
        "\n"
        "LEITO 02 — Paciente — D2 UTI — 01/01/2026 noturno\n"
        "\n"
        "Sinais vitais + balanço 24 h:\n"
        "\n"
        "Evolução / Eventos 24 h:\n"
    )


def test_evolucao_sai_sem_terapias_vigentes():  # a ficha-cola já traz a prescrição
    assert "Carvedilol" not in texto_do_plantao(plantao(leito_minimo(terapias=["CV: Carvedilol."])))[0]


def test_alerta_de_qualquer_leito_vem_antes_dos_avisos():
    em_dose_alta = [{"droga": "Hyponor", "ampolas": 4, "diluente_ml": 234, "ml_h": 70}]
    _, avisos = texto_do_plantao(
        plantao(
            leito_minimo(leito="01", avisos=["conferir a folha"], conduta=["TEV contraindicada."]),
            leito_minimo(leito="02", peso_kg=66, infusoes_continuas=em_dose_alta, conduta=["TEV contraindicada."]),
        )
    )
    assert str(avisos[0]).startswith("L02: ALERTA: Noradrenalina 1,13")
    assert list(map(str, avisos[1:])) == ["L01: conferir a folha"]


def test_alertas_da_prescricao_entram_nos_avisos():
    _, avisos = texto_do_plantao(plantao(leito_minimo()))
    assert list(map(str, avisos)) == [
        "L99: ALERTA: sem profilaxia de TEV nem anticoagulação prescrita, e o plano não diz por quê"
    ]


def test_plantao_cru_ou_preparado_da_o_mesmo_texto_e_os_mesmos_avisos():
    cru = plantao(leito_minimo(impressao=["PAC em ceftriaxona (D9, I: 30/12)."], admissao_uti="30/12", dia_uti="D9"))
    texto, avisos = texto_do_plantao(cru)
    assert "D3 — 01/01/2026" in texto and "ceftriaxona (D2, I: 30/12)" in texto
    assert "L99: dia de UTI estava D9, a conta dá D3 (admissão = D1) — corrigido" in map(str, avisos)
    assert "L99: ATB: estava D9, a conta dá D2 (início 30/12 = D0) — corrigido" in map(str, avisos)
    assert texto_do_plantao(preparar_plantao(cru)[0]) == (texto, avisos)
