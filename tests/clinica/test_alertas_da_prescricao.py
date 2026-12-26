"""Cruzamentos de segurança da prescrição: alergia, TEV, duplicidade, suspenso ainda prescrito e ACM."""

from typing import Any

import pytest

from plantao.clinica.alertas_da_prescricao import (
    checar,
    droga_antes,
    drogas_do_item,
    drogas_em,
    e_acm,
    prescritas_em,
    suspenso,
    suspensos_no_plano,
)
from plantao.contrato_do_plantao import Leito

ANTIBIOTICOS = ["Tazocin (piperacilina + tazobactam) 4,5 g EV 6/6 h", "Azitromicina 500 mg EV 1x/dia"]
TGI = ["TGI", ["Pantozol (pantoprazol) 40 mg EV jejum"]]
ANALGESIA = ["ANALGESIA", ["Paracetamol 750 mg VO 6/6 h"]]
ENOXAPARINA = ["PROFILAXIA", ["Clexane (enoxaparina) 40 mg SC 1x/dia"]]
FALTA_TEV = "ALERTA: sem profilaxia de TEV nem anticoagulação prescrita, e o plano não diz por quê"


def alertas(
    *,
    antibioticos: list[str] = ANTIBIOTICOS,
    sistemas: list[Any] | None = None,
    mais: list[Any] | None = None,
    alergia_na_ficha: str | None = None,
    **campos: Any,
) -> list[str]:
    """Alertas de um leito que, sem mudança nenhuma, não tem alerta. `mais` acrescenta blocos à prescrição."""
    prescricao = [TGI, ANALGESIA, ENOXAPARINA] if sistemas is None else sistemas
    dados = {
        "leito": "99", "nome": "Paciente", "idade_sexo": "60M", "dia_uti": "D2 UTI", "hd": "PNM",
        "dispositivos": "CVC", "alergia": "Dipirona",
        "ficha": {
            "infusoes": [["ATB", antibioticos]], "sistemas": prescricao + (mais or []), "vigiar": [], "lab": [],
            "alergia": alergia_na_ficha,
        },
    }  # fmt: skip
    return checar(Leito.model_validate(dados | campos))


def alertas_sem_tev(**campos: Any) -> list[str]:
    return alertas(sistemas=[TGI, ANALGESIA], **campos)


# ── alergia ──────────────────────────────────────────────────────────────────


def test_prescricao_sem_conflito_nao_alerta():
    assert alertas() == []


def test_marca_da_droga_alergica_alerta():
    dipirona = ["DOR", ["Novalgina (dipirona) 1 g EV 6/6 h"]]
    assert alertas(mais=[dipirona]) == ["ALERTA: alergia a Dipirona e dipirona prescrito (dipirona)"]


def test_reacao_cruzada_de_penicilina_com_cefalosporina():
    assert alertas(alergia="Penicilina", antibioticos=["Rocefin (ceftriaxona) 2 g EV 1x/dia"]) == [
        "ALERTA: alergia a Penicilina e ceftriaxona prescrito: reação cruzada possível, conferir a reação prévia"
    ]


@pytest.mark.parametrize("alergia", ["Nega", "Não há alergias conhecidas", "Sem alergias conhecidas"])
def test_alergia_negada_nao_alerta(alergia):
    assert alertas(alergia=alergia, terapias=["Dipirona 1 g EV 6/6 h"]) == []


@pytest.mark.parametrize(
    "alergia",
    [
        "Não tolera dipirona",
        "Não pode usar dipirona",
        "Nega outras; dipirona",
        "Dipirona (urticária).",
        "Dipirona - anafilaxia",
    ],
)
def test_alergia_escrita_de_outro_jeito_alerta(alergia):
    assert alertas(alergia=alergia, terapias=["Dipirona 1 g EV 6/6 h"]) == [
        f"ALERTA: alergia a {alergia} e dipirona prescrito (dipirona)"
    ]


@pytest.mark.parametrize(
    ("alergia", "item", "generico", "classe"),
    [
        ("AINEs", "Cetoprofeno 100 mg EV 12/12h", "cetoprofeno", "aine"),
        ("Anti inflamatórios", "Cetoprofeno 100 mg EV", "cetoprofeno", "aine"),
        ("AINH", "Cetoprofeno 100 mg EV", "cetoprofeno", "aine"),
        ("Beta-lactâmicos", "Tazocin 4,5 g EV", "piperacilina", "penicilina"),
        ("beta lactâmicos", "Tazocin 4,5 g EV", "piperacilina", "penicilina"),
        ("β-lactâmicos", "Tazocin 4,5 g EV", "piperacilina", "penicilina"),
        ("Penicilina", "Benzilpenicilina potássica 4 MUI EV 4/4h", "penicilina", "penicilina"),
        ("Penicilina", "Pip/tazo 4,5 g EV 6/6h", "piperacilina", "penicilina"),
        ("Penicilina", "Pipetazo 4,5 g EV", "piperacilina", "penicilina"),
        ("Penicilina", "Amox/clav 875 mg VO", "amoxicilina", "penicilina"),
        ("PNC", "Tazocin 4,5 g EV", "piperacilina", "penicilina"),
        ("Cefalosporinas", "Ceftriaxone 2 g EV", "ceftriaxona", "cefalosporina"),
        ("Carbapenem", "Meropenem 1 g EV", "meropenem", "carbapenemico"),
        ("Fluoroquinolonas", "Levofloxacino 750 mg EV", "levofloxacino", "quinolona"),
        ("Sulfa", "SMX-TMP 800/160 mg VO", "sulfametoxazol", "sulfonamida"),
        ("Sulfa", "Bactrim suspensão oral 20 ml 12/12h", "sulfametoxazol", "sulfonamida"),
        ("Metronidazol", "Flagyl 500 mg EV 8/8h", "metronidazol", "nitroimidazol"),
        ("Clindamicina", "Dalacin 600 mg EV", "clindamicina", "lincosamida"),
        ("Opioides", "Fentanest 50 mcg/h", "fentanil", "opioide"),
    ],
)
def test_alergia_por_classe_marca_e_abreviacao(alergia, item, generico, classe):
    assert alertas(alergia=alergia, antibioticos=[], terapias=[item]) == [
        f"ALERTA: alergia a {alergia} e {generico} prescrito ({classe})"
    ]


def test_cefepime_tem_reacao_cruzada_com_penicilina():
    (alerta,) = alertas(alergia="Penicilina", antibioticos=["Cefepime 2 g EV 8/8 h"])
    assert "cefepima prescrito: reação cruzada" in alerta


def test_sulfato_nao_e_sulfa():
    assert alertas(alergia="Sulfato ferroso", terapias=["ATB: Bactrim F 1 cp VO 12/12h"]) == []


def test_alergia_so_na_ficha_vale():
    achados = alertas(alergia=None, alergia_na_ficha="Dipirona", terapias=["Dipirona 1 g EV"])
    assert achados == ["ALERTA: alergia a Dipirona e dipirona prescrito (dipirona)"]


def test_droga_em_bomba_conta_como_prescrita():
    bomba = {"droga": "Fenta", "ampolas": 2, "diluente_ml": 80}
    assert alertas(alergia="Opioides", infusoes_continuas=[bomba]) == [
        "ALERTA: alergia a Opioides e fentanil prescrito (opioide)"
    ]


# ── profilaxia de TEV ────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "plano",
    [
        [],
        ["4. Profilaxias: TEV: Enoxaparina 40 mg/dia; LAMG: Pantoprazol"],
        ["4. Profilaxias: TEV: Enoxaparina 40 mg/dia, baixo risco"],
        ["4. Profilaxias: TEV sem contraindicação; LAMG: Pantoprazol"],
    ],
)
def test_sem_profilaxia_de_tev_e_sem_justificativa_alerta(plano):
    assert alertas_sem_tev(conduta=plano) == [FALTA_TEV]


@pytest.mark.parametrize(
    "plano",
    [
        ["4. Profilaxias: TEV: contraindicada (plaquetopenia); LAMG: pantoprazol."],
        "4. Profilaxias: TEV contraindicada (plaquetopenia).",
    ],
)
def test_tev_justificado_no_plano_nao_alerta(plano):
    assert alertas_sem_tev(conduta=plano) == []


def test_meias_elasticas_contam_como_profilaxia():
    assert alertas_sem_tev(terapias=["HEMATO: Meias elásticas MMII."]) == []


@pytest.mark.parametrize(
    "terapia",
    ["RENAL: Heparina 5.000 UI no selo do cateter de HD", "HEMATO: Enoxaparina suspensa por plaquetopenia."],
)
def test_heparina_de_selo_e_droga_suspensa_nao_sao_profilaxia(terapia):
    assert alertas_sem_tev(terapias=[terapia]) == [FALTA_TEV]


# ── duplicidade ──────────────────────────────────────────────────────────────


def test_dois_inibidores_de_bomba():
    assert alertas(mais=[["TGI", ["Omeprazol 40 mg VO"]]]) == ["ALERTA: dois IBP prescritos (pantoprazol, omeprazol)"]


@pytest.mark.parametrize(
    ("item", "generico"),
    [
        ("Omeprazol 40 mg VO", "omeprazol"),
        ("Nexium (esomeprazol) 40 mg EV", "esomeprazol"),
        ("Lansoprazol 30 mg SNE", "lansoprazol"),
        ("Dexlansoprazol 60 mg VO", "dexlansoprazol"),
        ("Rabeprazol 20 mg VO", "rabeprazol"),
    ],
)
def test_qualquer_segundo_ibp_alerta(item, generico):
    assert alertas(mais=[["TGI", [item]]]) == [f"ALERTA: dois IBP prescritos (pantoprazol, {generico})"]


@pytest.mark.parametrize("generico", ["cimetidina", "famotidina", "ranitidina"])
def test_anti_h2_repetido_alerta_e_nao_conta_como_segundo_ibp(generico):
    item = f"{generico.capitalize()} 50 mg EV"
    assert alertas(mais=[["TGI", [item]]]) == []
    assert alertas(mais=[["TGI", [item, item]]]) == [f"ALERTA: {generico} aparece em 2 itens da prescrição"]


def test_dois_anticoagulantes():
    achados = alertas(mais=[["CV", ["Xarelto (rivaroxabana) 20 mg VO"]]])
    assert achados == ["ALERTA: dois anticoagulante prescritos (enoxaparina, rivaroxabana)"]


def test_mesma_droga_em_dois_itens():
    itens = ["Novalgina (dipirona) 1 g EV 6/6 h", "Dipirona 1 g EV SN"]
    assert alertas(alergia="Nega", mais=[["DOR", itens]]) == ["ALERTA: dipirona aparece em 2 itens da prescrição"]


def test_droga_citada_na_condicao_do_item_nao_duplica():
    itens = [
        "Novalgina (dipirona) 1 g EV 6/6 h se dor ou febre",
        "Tramal (tramadol) 100 mg EV 8/8 h se dor refratária à dipirona",
    ]
    assert alertas(alergia="Nega", mais=[["DOR", itens]]) == []
    assert drogas_do_item(itens[1]) == ["tramadol"]


# ── suspensão ────────────────────────────────────────────────────────────────


def test_suspenso_no_plano_anterior_e_ainda_prescrito():
    assert alertas(plano_anterior=["1. Infeccioso: Suspendo Azitromicina (D2)."]) == [
        "ALERTA: o plano anterior mandou suspender azitromicina e ele continua na prescrição"
    ]


def test_suspenso_que_saiu_da_prescricao_nao_alerta():
    achados = alertas(
        plano_anterior=["- Azitromicina suspensa."],
        antibioticos=ANTIBIOTICOS[:1],
        mais=[["SUSPENSOS", ["Azitromicina"]]],
    )
    assert achados == []


@pytest.mark.parametrize(
    "bloco", [["SUSPENSAS", ["Dipirona 1 g EV"]], ["ANALGESIA", ["**Dipirona — SUSPENSA**"]]], ids=["bloco", "item"]
)
def test_item_suspenso_nao_conta_como_prescrito(bloco):
    assert alertas(mais=[bloco]) == []


@pytest.mark.parametrize(
    ("linha", "suspensas"),
    [
        ("1. Infeccioso: suspendo azitromicina e mantenho Tazocin (D3).", {"azitromicina"}),
        ("- Tazocin mantido e azitromicina suspensa.", {"azitromicina"}),
        ("- Azitromicina suspensa e Tazocin mantido", {"azitromicina"}),
        ("- Suspender dipirona e iniciar paracetamol 750 mg", {"dipirona"}),
        ("- Azitromicina: suspensa", {"azitromicina"}),
        ("- Azitromicina (D5): SUSPENSA.", {"azitromicina"}),
        ("- Suspensos: azitromicina, claritromicina.", {"azitromicina", "claritromicina"}),
        (
            "1. Infeccioso: suspendo azitromicina e claritromicina; mantenho Tazocin.",
            {"azitromicina", "claritromicina"},
        ),
        ("- Suspender: dipirona, cetoprofeno e tramadol.", {"dipirona", "cetoprofeno", "tramadol"}),
        ("- Azitromicina e claritromicina suspensas.", {"azitromicina", "claritromicina"}),
        (
            "- Suspendo azitromicina 500 mg EV e vancomicina (D5), mantenho meropenem",
            {"azitromicina", "vancomicina"},
        ),
        ("- Não suspender enoxaparina.", set()),
        ("- Avaliar suspensão do pantoprazol amanhã.", set()),
        ("- Se sangramento, suspender enoxaparina.", set()),
        ("- Caso piore, suspender azitromicina", set()),
        ("- Suspender enoxaparina se plaquetas < 50.000", set()),
        ("- Suspender Clexane 12 h antes da traqueostomia", set()),
    ],
)
def test_drogas_que_o_plano_mandou_suspender(linha, suspensas):
    assert suspensos_no_plano([linha]) == suspensas


def test_suspensao_oral_e_forma_farmaceutica():
    assert not suspenso("Bactrim suspensão oral")
    assert suspenso("Azitromicina SUSPENSA")
    assert prescritas_em("Bactrim 800/160 mg · Azitromicina suspensa") == ["sulfametoxazol"]


# ── ACM: a critério médico, a princípio suspenso ─────────────────────────────


@pytest.mark.parametrize(
    "bloco", [["ACM", ["Xarelto (rivaroxabana) 20 mg VO"]], ["CV", ["Xarelto 20 mg VO ACM"]]], ids=["bloco", "item"]
)
def test_anticoagulante_acm_nao_duplica(bloco):
    assert alertas(mais=[bloco]) == []


def test_anticoagulante_so_acm_nao_e_profilaxia():
    assert alertas_sem_tev(mais=[["ACM", ["Clexane (enoxaparina) 40 mg SC"]]]) == [FALTA_TEV]


def test_alergia_vale_para_item_acm():
    achados = alertas(mais=[["ACM", ["Novalgina (dipirona) 1 g EV"]]])
    assert achados == ["ALERTA: alergia a Dipirona e dipirona prescrito (dipirona)"]


@pytest.mark.parametrize(
    ("rotulo", "texto", "acm"),
    [("acm ", "Xarelto", True), ("CV", "Xarelto a critério médico", True), ("CV", "Xarelto 20 mg", False)],
)
def test_reconhecer_acm(rotulo, texto, acm):
    assert e_acm(rotulo, texto) is acm


# ── drogas no texto ──────────────────────────────────────────────────────────


def test_drogas_so_por_palavra_inteira():
    assert drogas_em("Clexane 40 mg; meropenem 1 g") == ["meropenem", "enoxaparina"]
    assert drogas_em("Numeroso, sem droga") == []


@pytest.mark.parametrize(
    ("texto", "generico"),
    [
        ("Ceftriaxona 2 g EV (D5", "ceftriaxona"),
        ("Ceftriaxona (D5) + Metronidazol (D3", "metronidazol"),
        ("Ceftriaxona (D5) + outro (D3", None),
        ("Ceftriaxona 2 g, (D3", None),
        ("Ceftriaxona " + "x" * 61, None),
    ],
)
def test_droga_mais_perto_antes_da_posicao(texto, generico):
    assert droga_antes(texto, len(texto)) == generico
