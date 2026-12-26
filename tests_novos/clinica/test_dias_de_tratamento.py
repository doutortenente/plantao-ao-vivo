"""Dias de ATB (início = D0) e de UTI (admissão = D1), decisão de 19/10/2026."""

from datetime import date

import pytest

from plantao.clinica.dias_de_tratamento import conferir_dias_soltos, contar_dias_de_atb, dia_de_uti

DIA = date(2026, 1, 1)
OUTUBRO = date(2026, 10, 19)


# ── ATB ──────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("escrito", "contado"),
    [
        ("Meronem (I: 01/01)", "Meronem (D0, I: 01/01)"),
        ("Meronem (D?, I: 31/12)", "Meronem (D1, I: 31/12)"),  # virada de ano
        ("Meronem (D2, I: 30/12)", "Meronem (D2, I: 30/12)"),
        ("Meronem (I: 30/12/25)", "Meronem (D2, I: 30/12/25)"),
        ("Bactrim suspensão oral 20 ml (I: 30/12)", "Bactrim suspensão oral 20 ml (D2, I: 30/12)"),
        ("Azitromicina (D?, I: 30/12) suspensa; Tazocin (D?, I: 30/12)",
         "Azitromicina (D?, I: 30/12) suspensa; Tazocin (D2, I: 30/12)"),
        ("Meropenem 1 g EV 8/8h (D?, I: 30/12). Azitromicina suspensa ontem.",
         "Meropenem 1 g EV 8/8h (D2, I: 30/12). Azitromicina suspensa ontem."),
        ("Suspenso: Azitromicina 500 mg EV (D5, I: 12/12) em 17/12.",
         "Suspenso: Azitromicina 500 mg EV (D5, I: 12/12) em 17/12."),
    ],
)  # fmt: skip
def test_inicio_e_d0_e_o_suspenso_nao_e_recontado(escrito, contado):
    contagem = contar_dias_de_atb(escrito, DIA)
    assert (contagem.texto, contagem.avisos) == (contado, [])


def test_d_errado_e_corrigido_e_avisado():
    contagem = contar_dias_de_atb("Tazocin 4,5 g (D3, I: 30/12)", DIA)
    assert contagem.texto == "Tazocin 4,5 g (D2, I: 30/12)"
    assert contagem.avisos == ["ATB: estava D3, a conta dá D2 (início 30/12 = D0) — corrigido"]


@pytest.mark.parametrize(
    ("escrito", "data", "aviso"),
    [
        ("y (D0, I: 02/01)", DIA, "ATB com início 02/01 daria D364 ((D0, I: 02/01)): conferir a data de início"),
        ("Meronem (D3, I: 20/10)", OUTUBRO,
         "ATB com início 20/10 daria D364 ((D3, I: 20/10)): conferir a data de início"),
        ("x (I: 05/01/2026)", DIA, "ATB com início inválido ou depois do plantão: (I: 05/01/2026)"),
        ("x (I: 31/02)", DIA, "ATB com início inválido ou depois do plantão: (I: 31/02)"),
    ],
)  # fmt: skip
def test_inicio_implausivel_nao_e_escrito(escrito, data, aviso):
    contagem = contar_dias_de_atb(escrito, data)
    assert (contagem.texto, contagem.avisos) == (escrito, [aviso])


@pytest.mark.parametrize(("inicio", "dias", "avisa"), [("02/11/2025", 60, False), ("01/11/2025", 61, True)])
def test_mais_de_60_dias_com_ano_conta_e_avisa(inicio, dias, avisa):
    contagem = contar_dias_de_atb(f"x (I: {inicio})", DIA)
    assert contagem.texto == f"x (D{dias}, I: {inicio})"
    assert bool(contagem.avisos) is avisa


def test_sem_data_do_plantao_nao_conta():
    contagem = contar_dias_de_atb("Meronem (D?, I: 30/12)", None)
    assert (contagem.texto, contagem.avisos, contagem.dias_por_droga) == ("Meronem (D?, I: 30/12)", [], {})


def test_dias_por_droga():
    contagem = contar_dias_de_atb("Ceftriaxona (D?, I: 30/12) + Azitromicina (I: 31/12)", DIA)
    assert contagem.dias_por_droga == {"ceftriaxona": 2, "azitromicina": 1}


# ── "(Dn)" sem a data de início ──────────────────────────────────────────────


def test_d_solto_divergente_avisa():
    texto = "- Mantido Tazocin (D3) + Azitromicina (D2, I: 30/12); hemoculturas."
    assert conferir_dias_soltos(texto, "conduta", {"piperacilina": 2}) == [
        '`conduta` tem "…Mantido Tazocin (D3)", mas a conta dá D2 para piperacilina: conferir'
    ]


def test_d_solto_e_da_droga_da_propria_oracao():
    texto = "- Ceftriaxona (D2, I: 30/12) + Metronidazol (D3)"
    assert conferir_dias_soltos(texto, "conduta", {"ceftriaxona": 2}) == []


def test_d_interrogacao_vai_para_o_conferir():
    assert conferir_dias_soltos("ATB: Meronem 1 g EV 8/8h (D?)", "terapias", {}) == [
        '"D?" sem data de início em `terapias`: ATB: Meronem 1 g EV 8/8h (D?)'
    ]
    assert conferir_dias_soltos("ATB: Tazocin (D?, I: 30/12)", "terapias", {}) == [
        '"D?" não calculado em `terapias`: ATB: Tazocin (D?, I: 30/12)'
    ]
    assert conferir_dias_soltos("ATB: Tazocin (D?, I: 30/12) suspenso", "terapias", {}) == []


# ── UTI ──────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("escrito", "admissao", "data", "contado"),
    [
        (None, "01/01/2026", DIA, "D1 UTI"),
        ("D3 UTI", "30/12", DIA, "D3 UTI"),
        ("D3", "30/12", DIA, "D3"),
        ("D7 UTI", None, DIA, "D7 UTI"),
        ("D7 UTI", "30/12", None, "D7 UTI"),
    ],
)
def test_admissao_e_d1(escrito, admissao, data, contado):
    assert dia_de_uti(escrito, admissao, data) == (contado, [])


def test_dia_de_uti_errado_e_corrigido_sem_mexer_no_resto():
    assert dia_de_uti("D5 UTI (DH 9)", "30/12", DIA) == (
        "D3 UTI (DH 9)",
        ["dia de UTI estava D5, a conta dá D3 (admissão = D1) — corrigido"],
    )
    assert dia_de_uti("D10 DH / D4 UTI", "17/10/2026", OUTUBRO)[0] == "D10 DH / D3 UTI"


@pytest.mark.parametrize(
    ("admissao", "daria"),
    [("20/10/2026", 0), ("25/10/2026", -5), ("20/10", 365), ("18/10/2025", 367)],
)
def test_admissao_implausivel_nao_mexe_no_dia(admissao, daria):
    assert dia_de_uti("D1 UTI", admissao, OUTUBRO) == (
        "D1 UTI",
        [f"admissao_uti {admissao} implausível para o plantão (daria D{daria}): dia de UTI não mexido, conferir"],
    )


def test_admissao_ilegivel_e_dia_fora_do_formato():
    assert dia_de_uti("D1 UTI", "ontem", OUTUBRO) == (
        "D1 UTI",
        ["admissao_uti ilegível (ontem): dia de UTI não calculado"],
    )
    assert dia_de_uti("4º dia UTI (DH 10)", "17/10/2026", OUTUBRO) == (
        "4º dia UTI (DH 10)",
        ['dia_uti fora do formato "Dn UTI" ("4º dia UTI (DH 10)"): a conta dá D3 UTI — conferir'],
    )
