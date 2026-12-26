"""Rascunho do chat: alertas no topo e uma vez só, Conferir por leito, conduta só com meta numérica."""

from pathlib import Path

import pytest
from clinica.leito_minimo import plantao_minimo_com_ficha

from plantao.clinica.avisos import aviso_do_leito
from plantao.contrato_do_plantao import Plantao
from plantao.entrega.mensagem_do_chat import mensagem_do_chat

AVISOS = [
    aviso_do_leito("99", "ALERTA: alergia a Dipirona e dipirona prescrita"),
    aviso_do_leito("99", "SpO2: 1 aferição ilegível"),
]
PAM_BAIXA = aviso_do_leito("99", "ALERTA: PAM baixa")
ALERTA = "- L99: alergia a Dipirona e dipirona prescrita"
WORD = Path("saida", "a.docx")


def plantao(meta=None, **campos) -> Plantao:
    return Plantao.model_validate(plantao_minimo_com_ficha(meta, **campos))


def secao(mensagem: str, titulo: str) -> list[str]:
    """As linhas abaixo de "**titulo**", até a linha em branco; vazio se a seção não saiu."""
    _, _, depois = mensagem.partition(f"**{titulo}**\n")
    return depois.split("\n\n")[0].splitlines()


# ── primeira linha ───────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("avisos", "erros", "contagem"),
    [
        ([], [], "0 itens"),
        (AVISOS, [], "1 item"),  # o alerta não conta: ele tem a seção dele
        ([*AVISOS, aviso_do_leito("99", "outro aviso")], [], "2 itens"),
        (AVISOS, ["ficha-cola com 2 página(s)"], "2 itens"),
    ],
)
def test_primeira_linha_diz_o_que_saiu_e_quantos_itens_para_conferir(avisos, erros, contagem):
    primeira = mensagem_do_chat(plantao(), avisos, [WORD, Path("saida", "b.pdf")], erros).splitlines()[0]
    assert primeira == f"Saíram a evolução e a ficha-cola de 1 leito (a.docx, b.pdf); {contagem} para conferir."


def test_dois_leitos_no_plural():
    um = plantao()
    dois = Plantao(meta=um.meta, leitos=[um.leitos[0], um.leitos[0].model_copy(update={"leito": "98"})])
    assert "de 2 leitos (a.docx)" in mensagem_do_chat(dois, [], [WORD]).splitlines()[0]


# ── seções ───────────────────────────────────────────────────────────────────


def test_alerta_sai_antes_do_conferir_e_nao_se_repete_nele():
    mensagem = mensagem_do_chat(plantao(alertas=["PAM 60 às 17 h"]), AVISOS, [WORD])
    assert secao(mensagem, "Alertas") == [ALERTA, "- L99: PAM 60 às 17 h"]
    assert secao(mensagem, "Conferir") == ["- L99: SpO2: 1 aferição ilegível"]
    assert mensagem.index("**Alertas**") < mensagem.index("**Conferir**")


def test_alerta_igual_do_motor_e_do_medico_sai_uma_vez():
    mensagem = mensagem_do_chat(plantao(alertas=["PAM baixa"]), [PAM_BAIXA], [WORD])
    assert secao(mensagem, "Alertas") == ["- L99: PAM baixa"]


def test_conferir_junta_os_itens_do_leito_numa_linha():
    mensagem = mensagem_do_chat(
        plantao(), [aviso_do_leito("99", "um"), aviso_do_leito("98", "dois"), aviso_do_leito("99", "três")], [WORD]
    )
    assert secao(mensagem, "Conferir") == ["- L99: um; três", "- L98: dois"]


def test_erro_da_conferencia_vem_antes_dos_alertas():
    mensagem = mensagem_do_chat(plantao(), AVISOS, [WORD], ["ficha-cola com 2 página(s) para 1 leito(s)"])
    assert secao(mensagem, "Não entregar ainda: a conferência achou erro") == [
        "- ficha-cola com 2 página(s) para 1 leito(s)"
    ]
    assert mensagem.index("**Não entregar ainda") < mensagem.index("**Alertas**")


def test_secao_sem_conteudo_nao_sai():
    linhas = mensagem_do_chat(plantao(), [], [WORD]).splitlines()
    assert [linha for linha in linhas if linha.startswith("**")] == []


def test_conduta_so_com_meta_numerica_e_com_o_tema_do_item():
    conduta = [
        "1. Infeccioso: mantido Tazocin.",
        "2. Hemodinâmico: noradrenalina para PAM >= 65 mmHg.",
        "3. Renal:",
        "- Diurese ≥ 0,5 ml/kg/h;",
        "- Evitar nefrotóxicos.",
        "4. Metabólico: alvo de glicemia da rotina",
    ]
    assert secao(mensagem_do_chat(plantao(conduta=conduta), [], [WORD]), "Conduta (metas)") == [
        "- L99 Hemodinâmico: noradrenalina para PAM >= 65 mmHg.",
        "- L99 Renal: Diurese ≥ 0,5 ml/kg/h",
        "- L99 Metabólico: alvo de glicemia da rotina",
    ]


def test_meta_de_linha_sem_tema_sai_so_com_o_leito():
    mensagem = mensagem_do_chat(plantao(conduta=["Hb < 7: transfundir"]), [], [WORD])
    assert secao(mensagem, "Conduta (metas)") == ["- L99: Hb < 7: transfundir"]


def test_ultima_linha_identifica_o_plantao_sem_aparecer_no_chat():
    assert mensagem_do_chat(plantao(), [], [WORD]).endswith("\n\n<!-- plantão: UTI 2 01/01/2026 noturno -->\n")


# ── alerta já dado ───────────────────────────────────────────────────────────


def test_alerta_ja_dado_no_mesmo_plantao_nao_se_repete():
    anterior = mensagem_do_chat(plantao(), AVISOS, [WORD])
    refeita = mensagem_do_chat(plantao(), [*AVISOS, PAM_BAIXA], [WORD], mensagem_anterior=anterior)
    assert secao(refeita, "Alertas") == [
        "- L99: PAM baixa",
        "- (1 alerta(s) já dado(s) na entrega anterior, não repetidos)",
    ]


def test_alerta_dado_na_primeira_rodada_nao_volta_na_terceira():
    primeira = mensagem_do_chat(plantao(), AVISOS, [WORD])
    segunda = mensagem_do_chat(plantao(), [*AVISOS, PAM_BAIXA], [WORD], mensagem_anterior=primeira)
    terceira = mensagem_do_chat(plantao(), [*AVISOS, PAM_BAIXA], [WORD], mensagem_anterior=segunda)
    assert secao(terceira, "Alertas") == ["- (2 alerta(s) já dado(s) na entrega anterior, não repetidos)"]


def test_alerta_que_sumiu_numa_rodada_e_voltou_nao_se_repete():
    primeira = mensagem_do_chat(plantao(), AVISOS, [WORD])
    segunda = mensagem_do_chat(plantao(), [], [WORD], mensagem_anterior=primeira)
    terceira = mensagem_do_chat(plantao(), AVISOS, [WORD], mensagem_anterior=segunda)
    assert secao(terceira, "Alertas") == ["- (1 alerta(s) já dado(s) na entrega anterior, não repetidos)"]


def test_rodada_reprovada_no_meio_guarda_o_dado_antes_e_nao_o_dela():
    primeira = mensagem_do_chat(plantao(), AVISOS, [WORD])
    com_outro = [*AVISOS, PAM_BAIXA]
    reprovada = mensagem_do_chat(plantao(), com_outro, [WORD], ["ficha-cola com 2 página(s)"], primeira)
    terceira = mensagem_do_chat(plantao(), com_outro, [WORD], mensagem_anterior=reprovada)
    assert secao(terceira, "Alertas") == [
        "- L99: PAM baixa",
        "- (1 alerta(s) já dado(s) na entrega anterior, não repetidos)",
    ]


@pytest.mark.parametrize("alerta", ["PAM --> 50", "PAM baixa\n\nconferir"])
def test_alerta_com_sinal_ou_linha_em_branco_e_lembrado(alerta):
    anterior = mensagem_do_chat(plantao(alertas=[alerta]), [], [WORD])
    refeita = mensagem_do_chat(plantao(alertas=[alerta]), [], [WORD], mensagem_anterior=anterior)
    assert secao(refeita, "Alertas") == ["- (1 alerta(s) já dado(s) na entrega anterior, não repetidos)"]


def test_alertas_ja_dados_ficam_num_comentario_de_uma_linha_no_fim():
    *_, guardados, identificacao = mensagem_do_chat(plantao(alertas=["PAM --> 50"]), [], [WORD]).splitlines()
    assert guardados.startswith("<!-- alertas já dados: ")
    assert guardados.index("-->") == len(guardados) - len("-->")  # o texto do alerta não fecha o comentário
    assert identificacao.startswith("<!-- plantão: ")


def test_alerta_de_rodada_reprovada_volta():
    reprovada = mensagem_do_chat(plantao(), AVISOS, [WORD], ["ficha-cola com 2 página(s)"])
    assert secao(mensagem_do_chat(plantao(), AVISOS, [WORD], mensagem_anterior=reprovada), "Alertas") == [ALERTA]


@pytest.mark.parametrize("meta", [{"data": "02/01/2026"}, {"turno": "diurno"}, {"unidade": "UTI 1"}])
def test_alerta_de_outro_plantao_volta(meta):  # a pasta de saída pode ser a mesma todo dia
    de_outro = mensagem_do_chat(plantao(meta), AVISOS, [WORD])
    assert secao(mensagem_do_chat(plantao(), AVISOS, [WORD], mensagem_anterior=de_outro), "Alertas") == [ALERTA]
