"""As regras da ficha-cola: o que entra em cada coluna, em que ordem e com que texto."""

import pytest
from clinica.leito_minimo import FICHA, leito_minimo, meta_minima

from plantao.clinica.calcular_leito import calcular_leito
from plantao.ficha_cola.contexto_da_ficha import (
    idade_e_sexo_por_extenso,
    janelas_da_ficha,
    linhas_das_infusoes,
    profilaxia_com_lamg,
    sem_glicemia,
    sem_horarios,
)

FOLHA = ("07", "09", "11", "13", "15", "17", "19", "21", "23", "01", "03", "05")
DIA_INTEIRO = {hora: 80 for hora in FOLHA}


def ficha(**campos):
    return FICHA | campos


# ── cabeçalho ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("escrito", "por_extenso"),
    [("76M", ("76 anos", "masculino")), ("90F", ("90 anos", "feminino")), ("?", ("?", "?"))],
)
def test_idade_e_sexo_por_extenso(escrito, por_extenso):
    assert idade_e_sexo_por_extenso(escrito) == por_extenso


# ── janelas ──────────────────────────────────────────────────────────────────


def janelas(meta=None, **campos):
    leito, meta = leito_minimo(**campos), meta_minima(**meta or {})
    return janelas_da_ficha(leito, meta, calcular_leito(leito, meta))


def test_folha_do_dia_inteiro_sai_07_05_com_a_data():
    diurese = [{"nome": "diurese", "serie": {f"{hora:02d}": 100 for hora in range(24)}}]
    controles, balanco = janelas(vitais={"PAM": DIA_INTEIRO}, perdas=diurese)
    assert controles == "01/01  ·  07 - 05 h"
    assert balanco == "07 - 05 h"


def test_janela_escrita_no_json_vale_quando_a_folha_e_inteira():
    escrita = ficha(janela_controles="escrita", janela_balanco="do balanço")
    assert janelas(vitais={"PAM": DIA_INTEIRO}, ficha=escrita) == ("escrita", "do balanço")


def test_janela_rebaixada_vence_a_do_json():
    noite = {hora: 80 for hora in ("19", "21", "23", "01", "03", "05")}
    escrita = ficha(janela_controles="01/01  ·  07 - 05 h", janela_balanco="07 - 05 h")
    assert janelas(vitais={"PAM": noite}, ficha=escrita) == ("19 - 05 h", "19 - 05 h")


def test_balanco_que_acaba_antes_dos_vitais_tem_a_propria_janela():
    vitais = {"PAM": {hora: 80 for hora in FOLHA[:8]}}
    dieta = [{"nome": "dieta SNE", "serie": {f"{hora:02d}": 40 for hora in range(7, 19)}}]
    assert janelas(vitais=vitais, ganhos=dieta) == ("07 - 21 h", "07 - 19 h")


def test_sem_folha_de_vitais_o_titulo_so_traz_a_data():
    diurese = [{"nome": "diurese", "serie": {"07": 500, "22": 500}}]
    assert janelas(perdas=diurese) == ("01/01", "07 - 23 h")


def test_sem_folha_de_vitais_a_janela_do_json_nao_passa():
    diurese = [{"nome": "diurese", "serie": {"10": 500, "04": 500}}]
    assert janelas(perdas=diurese, ficha=ficha(janela_controles="01/01  ·  07 - 05 h"))[0] == "01/01"


def test_recorte_pedido_nao_e_rebaixamento():
    pedido = {"janela": "07 - 19 h", "recorte": "07 - 19 h"}
    diurno = {"PAM": {hora: 80 for hora in FOLHA[:7]}}
    assert janelas(pedido, vitais=diurno, ficha=ficha(janela_controles="diurno"))[0] == "diurno"


# ── prescrição ───────────────────────────────────────────────────────────────


def test_ibp_sai_do_tgi_e_vai_para_profilaxia():
    linhas = profilaxia_com_lamg(
        [
            ("TGI", ["Pantozol (pantoprazol) 40 mg EV 1x/dia", "Bromoprida 10 mg EV 8/8 h"]),
            ("PROFILAXIA", ["Clexane (enoxaparina) 40 mg SC 1x/dia"]),
            ("SN", ["Zofran 8 mg EV até 8/8 h"]),
        ]
    )
    assert linhas == [
        ("TGI", ["Bromoprida 10 mg EV 8/8 h"]),
        ("PROFILAXIA", ["Clexane (enoxaparina) 40 mg SC 1x/dia", "Pantozol (pantoprazol) 40 mg EV 1x/dia"]),
        ("SN", ["Zofran 8 mg EV até 8/8 h"]),
    ]


@pytest.mark.parametrize(
    "droga",
    [
        *("Pantoprazol", "Omeprazol", "Esomeprazol", "Lansoprazol", "Dexlansoprazol", "Rabeprazol"),
        *("Cimetidina", "Famotidina", "Ranitidina"),
    ],
)
def test_todo_ibp_e_anti_h2_vai_para_profilaxia(droga):
    item = f"{droga} 40 mg"
    assert profilaxia_com_lamg([("TGI", [item])]) == [("PROFILAXIA", [item])]


def test_anti_h2_sem_profilaxia_cria_a_linha_antes_do_sn_e_o_acm_fica_onde_esta():
    linhas = profilaxia_com_lamg(
        [("TGI", ["Famotidina 20 mg EV"]), ("SN", ["Zofran 8 mg EV"]), ("ACM", ["Pantozol 40 mg EV"])]
    )
    assert linhas == [
        ("PROFILAXIA", ["Famotidina 20 mg EV"]),
        ("SN", ["Zofran 8 mg EV"]),
        ("ACM", ["Pantozol 40 mg EV"]),
    ]


def test_tira_afericao_e_escala_de_glicemia():
    linhas = [
        ("ENDÓCRINO", ["Synthroid (levotiroxina) 50 mcg => 05 · Humalog conforme Dx", "**G50% 4 amp EV se Dx < 70**"]),
        ("SN", ["Dextrostix 6/6 h"]),
        ("CV", ["AAS 100 mg => 13"]),
    ]
    assert sem_glicemia(linhas) == [
        ("ENDÓCRINO", ["Synthroid (levotiroxina) 50 mcg => 05"]),
        ("CV", ["AAS 100 mg => 13"]),
    ]


def test_insulina_em_horario_fixo_ou_em_bomba_fica():
    linhas = [("ENDÓCRINO", ["Lantus (glargina) 10 UI SC => 22", "Insulina regular em BIC 2 UI/h"])]
    assert sem_glicemia(linhas) == linhas


@pytest.mark.parametrize(
    ("escrito", "na_ficha"),
    [
        ("Fresubin 60 ml/h SNE · Água 200 ml 6/6 h => 10-16-22-04", "Fresubin 60 ml/h SNE · Água 200 ml 6/6 h"),
        ("Rocefin 1 g EV 12/12 h (D7, I: 25/10) => 10-22", "Rocefin 1 g EV 12/12 h (D7, I: 25/10)"),
        ("Synthroid 50 mcg VO => 06:30 · AAS 100 mg => 13", "Synthroid 50 mcg VO · AAS 100 mg"),
        ("**Selozok 25 mg VO => 22**", "**Selozok 25 mg VO**"),
        ("Zofran 8 mg EV até 8/8 h", "Zofran 8 mg EV até 8/8 h"),
    ],
)
def test_prescricao_sai_sem_horarios(escrito, na_ficha):
    assert sem_horarios([("X", [escrito])]) == [("X", [na_ficha])]


# ── infusões ─────────────────────────────────────────────────────────────────

NORA = {"droga": "Hyponor", "ampolas": 4, "diluente_ml": 234, "ml_h": 2}
FENTANIL = {"droga": "fentanil", "ampolas": 5, "diluente_ml": 0, "ml_h": 1}


def infusoes(manuais, **campos):
    leito = leito_minimo(ficha=ficha(infusoes=manuais), **campos)
    return linhas_das_infusoes(leito.ficha, calcular_leito(leito, meta_minima()))


def test_sem_bomba_calculada_as_linhas_ficam_na_ordem_escrita():
    manuais = [("ATB", ["Rocefin 1 g"]), ("DVA", ["Isoproterenol 5 ml/h"])]
    assert infusoes(manuais) == manuais


def test_bombas_no_topo_e_a_droga_manual_entra_na_mesma_linha():
    linhas = infusoes(
        [("ATB", ["Rocefin 1 g"]), ("DVA", ["Isoproterenol 5 ml/h"])], infusoes_continuas=[FENTANIL, NORA], peso_kg=66
    )
    assert [rotulo for rotulo, _ in linhas] == ["DVA", "SEDAÇÃO", "ATB"]
    assert linhas[0][1] == ["Hyponor 16 mg/250 ml · 2 ml/h · 0,03 mcg/kg/min", "Isoproterenol 5 ml/h"]


VM_COM_ALTURA = {"idade_sexo": "90F", "peso_kg": 66, "altura_cm": 153, "sup_o2": "VM em PCV"}
VC = "VC 6 - 8 ml/kg (PP 46 kg): 276 - 368 ml"


def test_volume_corrente_vai_na_linha_da_vm():
    assert infusoes([("VM", ["PCV"])], **VM_COM_ALTURA) == [("VM", ["PCV", VC])]


def test_volume_corrente_sem_linha_da_vm_cria_a_linha():
    assert infusoes([], **VM_COM_ALTURA) == [("VM", [VC])]
