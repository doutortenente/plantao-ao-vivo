"""O ajuste de cada leito a uma folha: a ordem em que o espaço é cedido, e a medida no PDF."""

import pytest
from clinica.leito_minimo import FICHA, leito_minimo, meta_minima

from plantao.contrato_do_plantao import Plantao
from plantao.ficha_cola import caber_em_uma_folha
from plantao.ficha_cola.caber_em_uma_folha import ajustar_para_uma_folha
from plantao.ficha_cola.contexto_da_ficha import AjusteDaFicha

UM_LEITO = Plantao(meta=meta_minima(), leitos=[leito_minimo()])


@pytest.fixture
def ajustar_com(monkeypatch):
    """Ajusta o leito mínimo com uma regra no lugar da medida: `cabe(ajuste)` diz se a folha dá."""

    def ajustar(cabe):
        medidas = []

        def medir(candidatas):
            medidas.append(len(candidatas))
            return [cabe(ajuste) for _, ajuste in candidatas]

        monkeypatch.setattr(caber_em_uma_folha, "_cabem", medir)
        ajustes, nao_couberam = ajustar_para_uma_folha(UM_LEITO)
        assert len(medidas) <= 3  # cada rodada de medida é uma chamada só do LibreOffice
        return ajustes["99"], nao_couberam

    return ajustar


def test_folha_folgada_fica_no_corpo_10_com_14_linhas(ajustar_com):
    assert ajustar_com(lambda ajuste: True) == (AjusteDaFicha(linhas_de_anotacao=14), [])


def test_anotacoes_descem_antes_de_o_exame_ficar_compacto(ajustar_com):
    ajuste, _ = ajustar_com(lambda ajuste: ajuste.exame_compacto or ajuste.linhas_de_anotacao <= 3)
    assert ajuste == AjusteDaFicha(linhas_de_anotacao=3)


def test_exame_fica_compacto_antes_de_a_letra_descer(ajustar_com):
    ajuste, _ = ajustar_com(lambda ajuste: ajuste.exame_compacto)
    assert ajuste == AjusteDaFicha(linhas_de_anotacao=14, exame_compacto=True)


def test_letra_desce_um_degrau_por_vez(ajustar_com):
    ajuste, _ = ajustar_com(lambda ajuste: ajuste.corpo < 10)
    assert ajuste == AjusteDaFicha(corpo=9.5, linhas_de_anotacao=14)


@pytest.mark.parametrize(
    "variante", [{"denso": True}, {"sn_na_coluna_3": True}, {"denso": True, "sn_na_coluna_3": True}]
)
def test_variante_so_entra_quando_a_mais_arejada_nem_no_minimo_cabe(ajustar_com, variante):
    esperado = AjusteDaFicha(linhas_de_anotacao=14, **variante)

    def cabe(ajuste):
        return (ajuste.denso, ajuste.sn_na_coluna_3) == (esperado.denso, esperado.sn_na_coluna_3)

    assert ajustar_com(cabe) == (esperado, [])


def test_nada_cabe_sai_no_minimo_e_o_leito_e_acusado(ajustar_com):
    minimo = AjusteDaFicha(corpo=9, linhas_de_anotacao=0, exame_compacto=True, denso=True, sn_na_coluna_3=True)
    assert ajustar_com(lambda ajuste: False) == (minimo, ["99"])


def test_onze_e_treze_linhas_nao_sao_tentadas(ajustar_com):
    ajuste, _ = ajustar_com(lambda ajuste: ajuste.linhas_de_anotacao <= 13)
    assert ajuste.linhas_de_anotacao == 12


def test_medida_no_pdf_separa_o_leito_leve_do_que_nao_cabe():
    itens = [f"Droga {n} (genérico) 10 mg EV 8/8 h" for n in range(80)]
    pesado = leito_minimo(leito="02", ficha=FICHA | {"sistemas": [["CV", itens]]})
    plantao = Plantao(meta=meta_minima(), leitos=[leito_minimo(leito="01"), pesado])
    ajustes, nao_couberam = ajustar_para_uma_folha(plantao)
    assert ajustes["01"].corpo == 10
    assert nao_couberam == ["02"]


def test_exame_compacto_poe_o_leito_pesado_em_uma_folha():
    """Leito fictício perto do limite: em 9,5 pt, só cabe com o exame compacto."""
    ficha = {
        "infusoes": [
            ["DVA", ["Noradrenalina 16 mg/250 ml 12 ml/h", "Vasopressina 20 UI/100 ml 6 ml/h"]],
            ["SEDAÇÃO", ["Fentanil 2.500 mcg/250 ml 10 ml/h", "Midazolam 150 mg/150 ml 8 ml/h"]],
            ["ATB", ["Meropenem 2 g EV 8/8 h", "Vancomicina 1 g EV 12/12 h", "Fluconazol 400 mg EV 1x/dia"]],
            ["VM", ["PCV 18 cmH2O · PEEP 10 · FiO2 50 % · FR 22"]],
            ["DIETA", ["Fresubin HP Energy 60 ml/h SNE · Água 200 ml 6/6 h"]],
            ["TRS", ["CVVHDF 25 ml/kg/h · UF 100 ml/h"]],
        ],
        "sistemas": [
            ["NEURO", ["Fenitoína 100 mg EV 8/8 h", "Quetiapina 25 mg SNE 12/12 h"]],
            ["CV", ["Hidrocortisona 50 mg EV 6/6 h", "Amiodarona 600 mg/dia EV em BIC"]],
            ["RESP", ["Inalação com Berotec 10 gotas 6/6 h"]],
            ["TGI", ["Pantozol (pantoprazol) 40 mg EV 1x/dia", "Bromoprida 10 mg EV 8/8 h"]],
            ["ENDÓCRINO", ["Insulina regular em BIC conforme protocolo"]],
            ["ANALGESIA", ["Paracetamol 750 mg SNE 6/6 h", "Dipirona 1 g EV 6/6 h"]],
        ],
        "vigiar": ["Nora 12 ml/h: meta PAM ≥ 65", "Hemoculturas 2 amostras", "Lactato de controle em 6 h"],
        "exames": ["RX tórax 31/12: consolidação em base D", "TC crânio 30/12: sem sangramento"],
        "lab": ["Hb 9,6 | Plaq 200", "Na 138 | K 4,0", "UR 60 | CR 1,5"],
    }
    ajustes, nao_couberam = ajustar_para_uma_folha(Plantao(meta=meta_minima(), leitos=[leito_minimo(ficha=ficha)]))
    assert nao_couberam == []
    assert (ajustes["99"].corpo, ajustes["99"].exame_compacto, ajustes["99"].denso) == (9.5, True, False)
