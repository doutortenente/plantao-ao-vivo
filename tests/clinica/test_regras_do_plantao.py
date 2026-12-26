"""Regras que cruzam campos do plantão: o que barra a geração (erro) e o que vai para o Conferir (aviso)."""

import json
import re

import pytest
from typer.testing import CliRunner

from plantao.clinica.calcular_leito import preparar_plantao
from plantao.clinica.regras_do_plantao import Achado, conferir_regras_do_plantao, validar_plantao
from plantao.contrato_do_plantao import Plantao
from plantao.ficha_cola.contexto_da_ficha import TITULOS_DA_COLUNA_3
from plantao.linha_de_comando import app


def plantao_certo(**campos_do_leito):
    """Um leito que não dá erro nem aviso; cada teste troca só o campo que prova a regra."""
    ficha = {
        "infusoes": [["ATB", ["Tazocin (piperacilina + tazobactam) 4,5 g EV 6/6 h"]]],
        "sistemas": [["PROFILAXIA", ["Clexane (enoxaparina) 40 mg SC 1x/dia"]]],
        "vigiar": ["Rever ATB", "Cultura", "Desmame"],
        "lab": ["Hb 10,6"],
    }
    leito = {
        "leito": "99",
        "nome": "X",
        "idade_sexo": "60M",
        "dia_uti": "D2 UTI",
        "hd": "PNM",
        "alergia": "nega",
        "dispositivos": "CVC",
        "laboratorio": ["HB: 10,60 g/dl"],
        "terapias": ["ATB: Tazocin 4,5 g EV 6/6 h"],
        "impressao": ["Choque séptico em melhora"],
        "conduta": ["1. Manter ATB", "2. Profilaxias: TEV, LAMG, cabeceira"],
        "ficha": ficha,
    }
    meta = {"unidade": "UTI 2", "data": "01/01/2026", "turno": "noturno", "data_prescricao": "01/01"}
    return {"meta": meta, "leitos": [leito | campos_do_leito]}


def com_ficha(**campos_da_ficha):
    dados = plantao_certo()
    dados["leitos"][0]["ficha"] |= campos_da_ficha
    return dados


def erros_de(dados):
    return validar_plantao(dados)[0]


def avisos_de(dados):
    erros, avisos = validar_plantao(dados)
    assert erros == []
    return avisos


def tem(mensagens, trecho):
    return any(trecho in mensagem for mensagem in mensagens)


# ── o plantão inteiro ────────────────────────────────────────────────────────


def test_plantao_certo_passa_limpo():
    assert validar_plantao(plantao_certo()) == ([], [])


def test_fora_do_contrato_devolve_os_erros_do_contrato():
    dados = plantao_certo(hd=["PAC", "Choque"])
    del dados["meta"]["data_prescricao"]
    assert validar_plantao(dados) == (["meta: falta data_prescricao", "leito 99: hd tem de ser texto"], [])


def test_achado_traz_o_nivel_e_o_leito():
    dados = plantao_certo(alergia="Dipirona", dieta="VO ?")
    dados["leitos"][0]["ficha"]["alergia"] = "nega"
    achados = conferir_regras_do_plantao(Plantao.model_validate(dados))
    assert [(achado.nivel, achado.leito) for achado in achados] == [("erro", "99"), ("aviso", "99")]
    assert achados[1] == Achado("aviso", "99", '"?" em `dieta`: VO ?')


def test_leito_repetido_e_erro():
    dados = plantao_certo()
    dados["leitos"] *= 2
    assert erros_de(dados) == ["leito 99: leito repetido no JSON"]


def test_dia_de_uti_sai_da_admissao():
    dados = plantao_certo(admissao_uti="31/12/2025")
    del dados["leitos"][0]["dia_uti"]
    assert validar_plantao(dados) == ([], [])
    assert conferir_regras_do_plantao(Plantao.model_validate(dados)) == []
    assert "dia_uti" not in dados["leitos"][0]  # o plantão recebido não muda


def test_plantao_cru_e_preparado_dao_o_mesmo():
    dados = plantao_certo(
        admissao_uti="31/12/2025",
        laboratorio="HB: 10,6 g/dl\nUR: 40 mg/dl",  # texto com quebras de linha vale como lista
        conduta=["1. Manter ATB (revisar)", "2. Profilaxias: TEV, LAMG, cabeceira"],
        dieta="VO ?",
    )
    del dados["leitos"][0]["dia_uti"]  # sai de `admissao_uti`
    preparado, _ = preparar_plantao(Plantao.model_validate(dados))
    assert validar_plantao(dados) == (
        ['leito 99: "(revisar)" em `conduta`: dúvida vai para o Conferir, nunca para o bloco'],
        ['leito 99: "?" em `dieta`: VO ?'],
    )
    assert validar_plantao(preparado.model_dump()) == validar_plantao(dados)
    assert "dia_uti" not in dados["leitos"][0]


def test_sem_dia_de_uti_e_com_admissao_ilegivel_e_erro():
    erros, avisos = validar_plantao(plantao_certo(dia_uti=None, admissao_uti="?"))
    assert erros == ["leito 99: falta `dia_uti`"]
    assert avisos == ["leito 99: admissao_uti ilegível (?): dia de UTI não calculado"]


def test_avisos_da_contagem_dos_dias_vem_antes_dos_das_regras():
    avisos = avisos_de(plantao_certo(admissao_uti="30/12/2025", sup_o2="cateter ? L/min"))
    assert avisos == [
        "leito 99: dia de UTI estava D2, a conta dá D3 (admissão = D1) — corrigido",
        'leito 99: "?" em `sup_o2`: cateter ? L/min',
    ]


# ── o mesmo dado no leito e na ficha ─────────────────────────────────────────


def test_alergia_divergente_e_erro():
    dados = com_ficha(alergia="nega")
    dados["leitos"][0]["alergia"] = "Dipirona"
    assert erros_de(dados) == [
        'leito 99: alergia diverge: leito "Dipirona" × ficha "nega" (a ficha imprime o da ficha)'
    ]


def test_hipotese_e_dispositivo_divergentes_sao_aviso():
    avisos = avisos_de(com_ficha(hd="Outra coisa", disp="SVD"))
    assert tem(avisos, "hd diverge") and tem(avisos, "dispositivos diverge")


def test_negrito_caixa_e_separador_nao_sao_divergencia():
    dados = com_ficha(alergia="**DIPIRONA** · AAS")
    dados["leitos"][0]["alergia"] = "Dipirona, AAS"
    assert avisos_de(dados) == []


@pytest.mark.parametrize(
    ("no_laboratorio", "na_ficha"),
    [
        ("HB: 10,40 => 10,60 g/dl | PLAQ: 139.000 => 133.000 /mm3", "Hb 9,8 => 10,4 => 10,6 | Plaq 143 => 133 mil"),
        ("NA: 128,8 | K: 4,2", "Na 140,5 => 143,2 => **128,8** | K 4,8 => 4,2"),
        ("Gaso (29/11 05:10): pH 7,319 / pCO2 62,1", "pH 7,40 => 7,32 | pCO2 50,4 => 62,1"),
        ("HB: 10,6", "Hb 10,6 (13 h) (26/11)"),
    ],
)
def test_lab_da_ficha_compara_o_valor_atual_pelo_numero(no_laboratorio, na_ficha):
    dados = com_ficha(lab=[na_ficha])
    dados["leitos"][0]["laboratorio"] = [no_laboratorio]
    assert avisos_de(dados) == []


def test_lab_da_ficha_com_valor_atual_diferente_avisa():
    dados = com_ficha(lab=["Hb 9,8 => 10,4 => 11,6"])
    assert avisos_de(dados) == ["leito 99: lab da ficha com número que não está em `laboratorio`: 11,6"]


def test_lab_da_ficha_sem_laboratorio_no_leito_nao_avisa():
    assert avisos_de(plantao_certo(laboratorio=[])) == []


def test_atb_da_ficha_sem_nenhum_das_terapias_avisa():
    avisos = avisos_de(com_ficha(infusoes=[["ATB", ["Rocefin (ceftriaxona) 2 g EV 1x/dia"]]]))
    assert avisos == ["leito 99: ATB da ficha (ceftriaxona, rocefin) não bate com as terapias (tazocin)"]


def test_atb_que_so_em_parte_bate_avisa_os_que_sobram():
    dados = com_ficha(infusoes=[["ATB", ["Tazocin 4,5 g EV", "Zitromax 500 mg EV"]]])
    dados["leitos"][0]["terapias"] = ["ATB: Tazocin 4,5 g EV; Vancomicina 1 g EV"]
    assert avisos_de(dados) == ["leito 99: ATB diferente entre ficha (zitromax) e terapias (vancomicina)"]


def test_generico_entre_parenteses_conta_como_o_mesmo_atb():
    assert avisos_de(plantao_certo(terapias=["ATB: Piperacilina + tazobactam 4,5 g EV 6/6h."])) == []


# ── balanço, peso e bombas ───────────────────────────────────────────────────


@pytest.mark.parametrize("lado", ["ganhos", "perdas"])
def test_item_de_balanco_fora_do_dicionario_e_erro(lado):
    erros = erros_de(plantao_certo(**{lado: [{"nome": "xpto", "ml": 300}, {"nome": "soro EV", "ml": 100}]}))
    assert len(erros) == 1 and 'item de balanço "xpto" fora do dicionário' in erros[0]


def test_peso_ilegivel_avisa():
    assert avisos_de(plantao_certo(peso_kg="?")) == ['leito 99: `peso_kg` ilegível ("?"): nada por kg foi calculado']


def com_bomba(infusoes_da_ficha=(), outros_balanco=(), **campos):
    dados = plantao_certo(
        infusoes_continuas=[{"droga": "noradrenalina", "ampolas": 4, "diluente_ml": 234} | campos],
        outros_balanco=list(outros_balanco),
    )
    dados["leitos"][0]["ficha"]["infusoes"] += infusoes_da_ficha
    return dados


def test_bomba_certa_nao_avisa():
    assert avisos_de(com_bomba()) == []


def test_item_de_balanco_com_volume_negativo_avisa():
    perdas = [{"nome": "diurese", "ml": -300}, {"nome": "dreno", "serie": {"09": 50, "11": "-20", "13": "?"}}]
    assert avisos_de(plantao_certo(perdas=perdas)) == [
        "leito 99: diurese com volume negativo: conferir",
        "leito 99: dreno com volume negativo: conferir",
    ]


def test_item_de_balanco_repetido_avisa():
    ganhos = [{"nome": "Soro EV", "ml": 100}, {"nome": "soro  ev ", "ml": 100}, {"nome": "dieta", "ml": 0}]
    assert avisos_de(plantao_certo(ganhos=ganhos)) == ["leito 99: Soro EV aparece 2 vezes no balanço: conferir"]


def test_itens_de_balanco_diferentes_e_sem_sinal_nao_avisam():
    perdas = [{"nome": "dreno tórax D", "ml": 0}, {"nome": "dreno tórax E", "ml": "20"}]
    assert avisos_de(plantao_certo(perdas=perdas)) == []


def test_droga_fora_da_tabela_na_linha_dva_pode():
    # fora das calculadoras, fica manual na mesma linha DVA da que o motor calcula
    dados = com_ficha(infusoes=[["DVA", ["Isoproterenol 1 mg/250 ml 5 ml/h"]]])
    dados["leitos"][0]["infusoes_continuas"] = [{"droga": "Hyponor", "ampolas": 4, "diluente_ml": 234, "ml_h": 3}]
    assert validar_plantao(dados) == ([], [])


def test_droga_fora_da_tabela_e_erro():
    erros = erros_de(com_bomba(droga="amiodarona"))
    assert len(erros) == 1
    assert "`infusoes_continuas` (amiodarona): droga fora da tabela das calculadoras (adrenalina, " in erros[0]


def test_bomba_com_duas_diluicoes_nao_passa():
    assert tem(erros_de(com_bomba(volume_final_ml=250)), "use um dos dois")


@pytest.mark.parametrize(
    ("campos", "das_ampolas"), [({"volume_final_ml": 15}, "16"), ({"volume_final_ml": 30, "ml_por_ampola": 10}, "40")]
)
def test_volume_final_menor_que_o_das_ampolas_e_erro(campos, das_ampolas):
    erros = erros_de(com_bomba(diluente_ml=None, **campos))
    assert erros == [
        f"leito 99: `infusoes_continuas` (noradrenalina): `volume_final_ml` ({campos['volume_final_ml']} ml) menor "
        f"que o das ampolas ({das_ampolas} ml)"
    ]


@pytest.mark.parametrize("volume_final_ml", [0, 16])  # 0 = droga pura
def test_volume_final_que_cabe_as_ampolas_passa(volume_final_ml):
    assert erros_de(com_bomba(diluente_ml=None, volume_final_ml=volume_final_ml)) == []


def test_mesma_droga_em_duas_bombas_avisa():
    dados = com_bomba()
    dados["leitos"][0]["infusoes_continuas"] *= 2
    assert tem(avisos_de(dados), "Noradrenalina duas vezes em `infusoes_continuas`")


def test_droga_da_bomba_repetida_a_mao_na_ficha_e_erro():
    erros = erros_de(com_bomba(infusoes_da_ficha=[["DVA", ["Hyponor 5 ml/h"]]]))
    assert len(erros) == 1 and "`ficha.infusoes` linha DVA repete Noradrenalina" in erros[0]


def test_droga_escrita_a_mao_sem_a_bomba_avisa():
    avisos = avisos_de(com_bomba(infusoes_da_ficha=[["SEDAÇÃO", ["Fentanil 2 ml/h"]]]))
    assert avisos == [
        "leito 99: Fentanil escrita à mão na linha SEDAÇÃO da ficha: em `infusoes_continuas` o motor calcula "
        "concentração e dose"
    ]


def test_droga_se_necessario_ou_fora_das_linhas_de_bomba_nao_conta():
    a_mao = [["DVA", ["Nora se necessário"]], ["SN", ["Morfina 2 mg EV"]]]
    assert avisos_de(com_bomba(infusoes_da_ficha=a_mao)) == []


def test_droga_da_bomba_repetida_no_balanco_e_erro():
    erros = erros_de(com_bomba(outros_balanco=["Nora: 5 ml/h", "Fentanil: 2 ml/h"]))
    assert len(erros) == 1 and "`outros_balanco` repete Noradrenalina" in erros[0]


# ── texto ────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "campos",
    [
        {"conduta": ["1. Rever ATB (Revisar)", "2. Profilaxias"]},
        {"plano_anterior": ["Desmame (revisar)"]},
        {"ganhos": [{"nome": "soro EV (revisar)", "ml": 100}]},
        {"vitais": {"PAS": {"07": "146 (revisar)"}}},
    ],
)
def test_revisar_no_que_vai_para_o_bloco_e_erro(campos):
    (campo,) = campos
    assert erros_de(plantao_certo(**campos)) == [
        f'leito 99: "(revisar)" em `{campo}`: dúvida vai para o Conferir, nunca para o bloco'
    ]


def test_revisar_na_ficha_e_erro():
    assert tem(erros_de(com_ficha(exames=["TC de tórax (revisar)"])), '"(revisar)" em `ficha`')


def test_revisar_no_rodape_e_no_chat_pode():
    assert avisos_de(plantao_certo(avisos=["PAS 03 h ilegível (revisar)"], alertas=["Alergia (revisar)"])) == []


@pytest.mark.parametrize(
    "rotulo",
    [
        *("Gaso", "Gaso A", "Gaso (arterial)", "Gasometria arterial", "GASO"),
        *("Gaso (05/12)", "Gaso (00:34)", "Gaso A (00:34)", "Gaso (00:3?)"),
    ],
)
def test_gaso_sem_a_data_e_a_hora_da_coleta_e_erro(rotulo):
    erros = erros_de(plantao_certo(laboratorio=["HB: 10,6", f"{rotulo}: pH 7,31"]))
    assert len(erros) == 1 and "linha Gaso sem a data e a hora da coleta no rótulo" in erros[0]


@pytest.mark.parametrize(
    "rotulo",
    [
        *("Gaso (05/12 00:34)", "Gaso A (05/12 00:34)", "Gasometria arterial (05/12 00:34)", "Gaso (05/12/2026 00:34)"),
        *("Gaso (?)", "Gaso (05/12 ?)", "Gaso (? 00:34)", "Gaso (?/12 00:34)", "Gaso (05/12 0?:34)"),
    ],
)
def test_gaso_com_a_data_e_a_hora_da_coleta_ou_interrogacao_passa(rotulo):
    assert erros_de(plantao_certo(laboratorio=["HB: 10,6", f"{rotulo}: pH 7,31"])) == []


@pytest.mark.parametrize("separador", [" ", " - ", "–", ". ", "+", " / "])
def test_gaso_que_a_limpeza_resolve_nao_e_erro(separador):
    itens = separador.join(["pH 7,31", "Na 126", "K 3,1", "Hb 10", "Hct 30", "Glicose 100", "Lac 2"])
    assert erros_de(plantao_certo(laboratorio=["HB: 10,6", f"Gaso (05/12 00:34): {itens}"])) == []


@pytest.mark.parametrize(
    ("sobra", "tirar"),
    [
        *(("Na 126", "Na"), ("K+ 3,1", "K"), ("Hb: 10", "Hb"), ("Hct 30", "Hct"), ("Ht 30", "Ht")),
        *(("Glicose 100", "Glicose"), ("Gli 100", "Gli"), ("Na 126 K 3,1", "Na, K"), ("Na ?", "Na")),
    ],
)
def test_gaso_com_resto_do_gasometro_depois_da_limpeza_e_erro(sobra, tirar):
    linha = f"Gaso (05/12 00:34): pH não medido {sobra}"
    erros = erros_de(plantao_certo(laboratorio=["HB: 10,6", linha]))
    assert len(erros) == 1 and erros[0].startswith("leito 99: linha Gaso com ")
    assert f": tire {tirar} " in erros[0]


@pytest.mark.parametrize(
    ("corpo", "tirar"),
    [("Na 126; K 3,1", "tire Na, K "), ("Glicose 100", "tire Glicose "), ("não colhida", "tire a linha")],
)
def test_gaso_sem_nenhum_dos_sete_itens_e_erro(corpo, tirar):
    erros = erros_de(plantao_certo(laboratorio=["HB: 10,6", f"Gaso (05/12 00:34): {corpo}"]))
    assert len(erros) == 1 and erros[0].startswith("leito 99: linha Gaso sem nenhum dos 7 itens")
    assert tirar in erros[0]


def test_na_como_palavra_na_linha_gaso_nao_e_sodio():
    assert erros_de(plantao_certo(laboratorio=["HB: 10,6", "Gaso (05/12 00:34): pH não medido na coleta"])) == []


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("terapias", ["ATB: Tazocin 1?00 mg EV"]),
        ("terapias", ["ATB: Tazocin 4,5 g EV", "Corticoide desde D?"]),
        ("alergia", "?"),
        ("sup_o2", "VM PCV, PEEP 8, FiO2 ?%"),
        ("dieta", "enteral ? ml/h"),
        ("outros_balanco", ["Noradrenalina: ? -> 5 ml/h"]),
    ],
)
def test_interrogacao_avisa_o_campo(campo, valor):
    assert tem(avisos_de(plantao_certo(**{campo: valor})), f'"?" em `{campo}`')


def test_interrogacao_colada_a_palavra_nao_avisa():
    assert avisos_de(plantao_certo(evolucao=["Família perguntou: vai operar?"])) == []


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("dieta", "SNE | água: 200 ml 6/6 h"),
        ("sup_o2", "cateter | 3 L/min"),
        ("outros_balanco", ["PVC: 8 | SF 0,9%: 20 ml/h", "UF programada: 2.000 ml | 4 h"]),
    ],
)
def test_barra_em_texto_livre_avisa_uma_vez_por_campo(campo, valor):
    avisos = avisos_de(plantao_certo(**{campo: valor}))
    assert len(avisos) == 1 and f'`{campo}` com " | "' in avisos[0]


# ── prescrição da ficha ──────────────────────────────────────────────────────

SEM_AGUA = "DIETA em TNE sem a água pela sonda na ficha"


@pytest.mark.parametrize(
    ("itens", "avisa"),
    [
        (["Fresubin 60 ml/h SNE"], True),
        (["Fresubin 60 ml/h SNE · Água 200 ml 6/6 h"], False),
        (["Fresubin 60 ml/h SNE", "sem água prescrita"], False),
        (["Geral hipossódica VO"], False),
    ],
)
def test_dieta_pela_sonda_cobra_a_agua(itens, avisa):
    assert tem(avisos_de(com_ficha(infusoes=[["DIETA", itens]])), SEM_AGUA) is avisa


@pytest.mark.parametrize("rotulo", ["CV", " cv "])
def test_rotulo_de_sistema_na_coluna_3_vira_aviso(rotulo):
    assert avisos_de(com_ficha(lado_direito=["SN", rotulo])) == [
        "leito 99: `ficha.lado_direito` com CV: o combinado na coluna 3 é SN, ACM e SUSPENSOS; os itens desse rótulo "
        "saem lá, com o título CV"
    ]


def test_todo_rotulo_com_titulo_na_coluna_3_passa_sem_aviso():
    rotulos = [rotulo.lower() for rotulo in TITULOS_DA_COLUNA_3]
    assert avisos_de(com_ficha(lado_direito=[*rotulos, "Suspenso"])) == []


@pytest.mark.parametrize("item", ["Tridil 50 mg/250 ml EV ACM", "Tridil EV a critério médico"])
def test_item_acm_so_no_bloco_acm(item):
    avisos = avisos_de(com_ficha(sistemas=[["CV", [item]]]))
    assert avisos == [f'leito 99: "{item}" é ACM (a princípio suspenso): vai no bloco ACM, não em CV']
    assert avisos_de(com_ficha(sistemas=[["ACM", [item]]])) == []


def test_profilaxia_so_com_tev_e_lamg():
    itens = [
        "Clexane 40 mg SC",
        "Pantoprazol 40 mg EV",
        "Cimetidina 300 mg EV",
        "Pariet 20 mg VO",
        "Novalgina (dipirona) 1 g EV",
    ]
    assert avisos_de(com_ficha(sistemas=[["PROFILAXIA", itens]])) == [
        'leito 99: PROFILAXIA só tem TEV e LAMG; "Novalgina (dipirona) 1 g EV" vai em outro sistema'
    ]


def test_colirio_e_topico_vao_na_ficha_sem_aviso():
    assert avisos_de(com_ficha(sistemas=[["OFTALMO", ["Lacrifilm colírio"]], ["PELE", ["Dersani tópico"]]])) == []


# ── impressão, plano, pendências e alertas ───────────────────────────────────


@pytest.mark.parametrize("linha", ["IRA ↑", "Cr 1,4 => 2,0 → piora", "Lactato = 4"])
def test_seta_ou_igual_na_impressao_avisa(linha):
    assert tem(avisos_de(plantao_certo(impressao=[linha])), 'seta ou "=" na Impressão')


@pytest.mark.parametrize("linha", ["Choque, meta PAM >= 65 atingida", "Cr 1,4 => 2,0"])
def test_meta_e_serie_nao_sao_seta(linha):
    assert avisos_de(plantao_certo(impressao=[linha])) == []


def test_plano_sem_profilaxias_avisa():
    assert avisos_de(plantao_certo(conduta=["1. Manter ATB"])) == [
        "leito 99: plano sem a linha de Profilaxias (TEV, LAMG, cabeceira)"
    ]


def test_plano_mais_curto_que_a_impressao_avisa():
    avisos = avisos_de(plantao_certo(impressao=["Choque", "IRA", "PNM"], conduta=["1. Volume", "2. Profilaxias"]))
    assert avisos == ["leito 99: 3 problema(s) na Impressão e só 2 item(ns) no plano"]


def test_sem_plano_nao_cobra_o_plano():
    assert avisos_de(plantao_certo(conduta=[])) == []


@pytest.mark.parametrize(("quantas", "avisa"), [(2, True), (3, False), (7, False), (8, True)])
def test_pendencias_de_3_a_7(quantas, avisa):
    avisos = avisos_de(com_ficha(vigiar=["Rever ATB"] * quantas))
    assert tem(avisos, f"{quantas} pendência(s) na ficha") is avisa


@pytest.mark.parametrize(("quantos", "avisa"), [(3, False), (4, True)])
def test_ate_3_alertas(quantos, avisa):
    assert tem(avisos_de(plantao_certo(alertas=["Choque"] * quantos)), f"{quantos} alertas") is avisa


# ── comando e plantões reais ─────────────────────────────────────────────────


def rodar_validar(pasta, dados):
    arquivo = pasta / "plantao.json"
    arquivo.write_text(json.dumps(dados), encoding="utf-8")
    rodada = CliRunner().invoke(app, ["validar", str(arquivo)])
    return rodada.exit_code, rodada.output


def test_comando_validar_imprime_os_avisos_e_sai_0(tmp_path):
    assert rodar_validar(tmp_path, plantao_certo(dieta="VO ?")) == (
        0,
        'aviso: leito 99: "?" em `dieta`: VO ?\nValidação: OK\n',
    )


def test_comando_validar_sai_2_com_erro_de_regra(tmp_path):
    codigo, saida = rodar_validar(tmp_path, plantao_certo(terapias=["ATB: Tazocin (revisar)"]))
    assert codigo == 2
    assert '"(revisar)" em `terapias`' in saida and "Validação: OK" not in saida


ILEGIVEIS_DO_TURNO = {"noturno-19-12": [("13", "hd"), ("13", "ficha")], "diurno-20-12": [("13", "ficha")]}


@pytest.mark.real
def test_plantao_real_sem_erro_e_com_aviso_do_ilegivel(turno_real):
    texto = (turno_real / "plantao.json").read_text(encoding="utf-8")
    erros, avisos = validar_plantao(json.loads(texto))
    assert erros == []
    ilegiveis = [achado.groups() for aviso in avisos if (achado := re.match(r'leito (\d+): "\?" em `(\w+)`', aviso))]
    assert ilegiveis == ILEGIVEIS_DO_TURNO[turno_real.name]
