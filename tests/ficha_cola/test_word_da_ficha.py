"""O Word da ficha-cola: o que sai em cada parte da folha, com que destaque e em que tamanho."""

import re
import shutil
import subprocess

import pytest
from clinica.leito_minimo import FICHA, leito_minimo, meta_minima
from docx import Document
from docx.oxml.ns import qn
from docxtpl import DocxTemplate
from ficha_cola.ler_ficha import (
    achar,
    celulas_de_dentro,
    colunas,
    ficha_do_leito,
    fundo,
    fundo_da_celula,
    lados_com_borda,
    linhas,
    paragrafos,
)
from jinja2 import Environment, nodes

from plantao.clinica.calcular_leito import calcular_leito
from plantao.contrato_do_plantao import Plantao
from plantao.documentos.conferir_documentos import conferir_word
from plantao.documentos.converter_para_pdf import converter_para_pdf
from plantao.documentos.paginas_do_pdf import texto_das_paginas
from plantao.ficha_cola.contexto_da_ficha import AjusteDaFicha, contexto_do_leito
from plantao.ficha_cola.word_da_ficha import MODELO, gerar_word_da_ficha

# cinzas do fundo aprovados em 07/11/2026 (opção A)
CINZA_DA_FAIXA_DE_TITULO = "D0D0D0"
CINZA_DA_FAIXA_DE_SUBTITULO = "E0E0E0"
CINZA_DA_LINHA_ALTERNADA = "EFEFEF"

CHEIA = {
    "idade_sexo": "90F",
    "peso_kg": 66,
    "altura_cm": 153,
    "sup_o2": "VM em PCV",
    "vitais": {"PAS": [120, 88], "PAD": [70, 60], "SpO2": [98, 95], "Dx": [110, 200]},
    "ganhos": [{"nome": "dieta SNE", "ml": 480}],
    "perdas": [{"nome": "diurese (SVD)", "ml": 300}, {"nome": "dreno", "ml": 100}],
    "evacuacao": "2x",
    "laboratorio": ["CR: 1,50 mg/dl"],
    "infusoes_continuas": [{"droga": "Hyponor", "ampolas": 4, "diluente_ml": 234, "ml_h": 2}],
    "ficha": {
        "infusoes": [["ATB", ["Rocefin (ceftriaxona) 1 g EV 12/12 h => 10-22"]], ["VM", ["PCV · PEEP 6"]]],
        "sistemas": [
            ["PELE", ["Comfeel TOP"]],
            ["SN", ["Zofran (ondansetrona) 8 mg EV até 8/8 h"]],
            ["ACM", ["Xarelto (rivaroxabana) 20 mg VO"]],
            ["SUSPENSOS", ["Tazocin 4,5 g EV"]],
        ],
        "vigiar": ["Lactato em **6 h**"],
        "exames": ["RX: sem **consolidação**"],
        "lab": ["Hb 9,6 | Plaq 200", "Na 138"],
    },
}
META_DE_12_H = meta_minima(horas_balanco=12)
QUADROS_DO_EXAME = ["NEURO", "RESPIRATÓRIO", "HEMODINÂMICA", "RENAL · METABÓLICO", "TGI · NUTRIÇÃO", "INFECTO · PELE"]


@pytest.fixture(scope="module")
def cheia():
    return ficha_do_leito(leito_minimo(**CHEIA), META_DE_12_H)


# ── cabeçalho ────────────────────────────────────────────────────────────────


def cabecalho(**campos):
    return "\n".join(linhas(ficha_do_leito(leito_minimo(**campos), meta_minima())))


def test_cabecalho_traz_idade_sexo_peso_altura_hd_e_dispositivos():
    texto = cabecalho(nome="MARIA DA SILVA", peso_kg=70, altura_cm=172, hd="PNM", dia_uti="D4 UTI (admissão 02/01)")
    assert "Maria da Silva\n     D4 UTI     Idade:  60 anos     Sexo:  masculino     Peso:  70 kg" in texto
    assert "Altura:  172 cm\nHD:  PNM\nDisp.:  CVC\nAlergia:  nega\nNoturno  ·  01/01/2026" in texto


@pytest.mark.parametrize(
    ("medidas", "na_ficha"),
    [
        ({"peso_kg": 70}, "Peso:  70 kg     Altura:  ?"),
        ({"altura_cm": 165}, "Peso:  ?     Altura:  165 cm"),
        ({}, "Peso:  ?     Altura:  ?"),
    ],
)
def test_medida_que_falta_sai_com_interrogacao(medidas, na_ficha):
    assert na_ficha in cabecalho(**medidas)


def test_o_bloco_da_ficha_encurta_o_cabecalho():
    texto = cabecalho(ficha=FICHA | {"hd": "PNM grave", "disp": "TOT", "alergia": "dipirona"})
    assert "HD:  PNM grave\nDisp.:  TOT\nALERGIA:  DIPIRONA" in texto


def test_alergia_sai_em_caixa_e_nega_sai_sem():
    com = ficha_do_leito(leito_minimo(alergia="dipirona"), meta_minima())
    sem = ficha_do_leito(leito_minimo(), meta_minima())
    assert lados_com_borda(achar(com, "ALERGIA:")) == {"top", "left", "bottom", "right"}
    assert lados_com_borda(achar(sem, "Alergia:")) == set()


# ── controles e balanço ──────────────────────────────────────────────────────


def test_vitais_em_grade_com_flag(cheia):
    controles = colunas(cheia)[0]
    assert controles[1:5] == ["PAS", "120 - 88", "1x<90", "PAD"]
    assert controles[controles.index("SpO2") + 1] == "98 - 95 %"
    assert controles[controles.index("Dx") + 1 :][:2] == ["200 / 110", "1x>180"]


def test_balanco_sem_ganhos_com_bh_debito_e_kdigo(cheia):
    controles = colunas(cheia)[0]
    comeco = next(i for i, linha in enumerate(controles) if linha.startswith("BALANÇO"))
    assert controles[comeco + 1 : controles.index("LABORATÓRIO")] == [
        *("Diurese", "300 ml", "Dreno", "100 ml", "BH", "+80 ml"),
        *("Débito", "0,38 ml/kg/h em 12 h   KDIGO 2", "Evac.", "2x"),
    ]


@pytest.mark.parametrize(
    ("escrito", "na_grade"), [("2x [melena, 300 ml]", "2x [melena, 300 ml]"), ("2x, 300 ml", "2x, 300")]
)
def test_volume_da_evacuacao_so_sai_entre_colchetes(escrito, na_grade):
    controles = colunas(ficha_do_leito(leito_minimo(evacuacao=escrito), meta_minima()))[0]
    assert controles[controles.index("Evac.") + 1] == na_grade


def test_nome_de_perda_sai_inteiro_e_linha_livre_do_balanco_nao_entra():
    perdas = [{"nome": "dreno | tórax", "ml": 200}, {"nome": "dreno penrose região inguinal direita", "ml": 100}]
    leito = leito_minimo(perdas=perdas, outros_balanco=["PVC: 8"], dieta="SNE | água: 200 ml")
    controles = colunas(ficha_do_leito(leito, meta_minima()))[0]
    assert controles[controles.index("Dreno | tórax") + 1] == "200 ml"
    assert controles[controles.index("Dreno penrose região inguinal direita") + 1] == "100 ml"
    assert not any("PVC" in linha or "água" in linha for linha in controles)


@pytest.mark.parametrize(
    ("na_folha", "na_grade"), [("resíduo gástrico", "Resíduo"), ("UF (CVVHDF)", "UF"), ("débito SNG", "SNG")]
)
def test_rotulo_comprido_sai_curto_na_grade(na_folha, na_grade):
    leito = leito_minimo(perdas=[{"nome": na_folha, "ml": 50}])
    assert na_grade in colunas(ficha_do_leito(leito, meta_minima()))[0]


def test_laboratorio_leva_o_clcr(cheia):
    controles = colunas(cheia)[0]
    assert controles[-3:] == ["Hb 9,6   |   Plaq 200", "Na 138", "ClCr 26 ml/min (Cockcroft-Gault)"]


# ── prescrição e pendências ──────────────────────────────────────────────────


def test_prescricao_inteira_sem_horarios(cheia):
    assert colunas(cheia)[1] == [
        "PRESCRIÇÃO  01/01",
        "INFUSÕES E TERAPIAS",
        *("DVA", "Hyponor 16 mg/250 ml  ·  2 ml/h  ·  0,03 mcg/kg/min"),
        *("ATB", "Rocefin (ceftriaxona) 1 g EV 12/12 h"),
        *("VM", "PCV · PEEP 6", "VC 6 - 8 ml/kg (PP 46 kg): 276 - 368 ml"),
        "POR SISTEMAS",
        *("PELE", "Comfeel TOP"),
        *("SN", "Zofran (ondansetrona) 8 mg EV até 8/8 h"),
    ]


def test_acm_e_suspensos_vao_para_a_coluna_3(cheia):
    assert colunas(cheia)[2] == [
        *("PENDÊNCIAS", "□  Lactato em 6 h"),
        *("ACM  ·  a princípio suspenso", "Xarelto (rivaroxabana) 20 mg VO"),
        *("SUSPENSOS", "Tazocin 4,5 g EV"),
        *("EXAMES", "– RX: sem consolidação"),
        "ANOTAÇÕES / NOVOS EXAMES",
    ]


def test_sn_vai_para_a_coluna_3_so_na_variante_do_ajuste():
    ficha = ficha_do_leito(leito_minimo(**CHEIA), META_DE_12_H, AjusteDaFicha(sn_na_coluna_3=True))
    _, prescricao, acao = colunas(ficha)
    assert "SN" not in prescricao
    assert acao[2:4] == ["SE NECESSÁRIO", "Zofran (ondansetrona) 8 mg EV até 8/8 h"]


def colunas_com(**campos_da_ficha):
    ficha = ficha_do_leito(leito_minimo(**CHEIA | {"ficha": CHEIA["ficha"] | campos_da_ficha}), META_DE_12_H)
    _, prescricao, acao = colunas(ficha)
    return prescricao, acao


SN_NA_COLUNA_3 = ("SE NECESSÁRIO", "Zofran (ondansetrona) 8 mg EV até 8/8 h")
ACM_NA_COLUNA_3 = ("ACM  ·  a princípio suspenso", "Xarelto (rivaroxabana) 20 mg VO")
SUSPENSOS_NA_COLUNA_3 = ("SUSPENSOS", "Tazocin 4,5 g EV")


@pytest.mark.parametrize("lado_direito", [["sn"], ["SN", "ACM"]])
def test_lado_direito_do_json_manda(lado_direito):
    """Leva o SN para a coluna 3; ACM e SUSPENSOS vão sempre, mesmo sem estar na lista."""
    prescricao, acao = colunas_com(lado_direito=lado_direito)
    assert not {"SN", "ACM", "SUSPENSOS"} & set(prescricao)
    assert acao[2:-3] == [*SN_NA_COLUNA_3, *ACM_NA_COLUNA_3, *SUSPENSOS_NA_COLUNA_3]


def test_lado_direito_com_rotulo_de_sistema_imprime_o_item_na_coluna_3_com_o_rotulo():
    prescricao, acao = colunas_com(lado_direito=["pele", "ATB"])
    assert "PELE" not in prescricao and "ATB" not in prescricao
    assert "SN" in prescricao
    assert acao[2:-3] == [
        *ACM_NA_COLUNA_3,
        *SUSPENSOS_NA_COLUNA_3,
        *("ATB", "Rocefin (ceftriaxona) 1 g EV 12/12 h"),
        *("PELE", "Comfeel TOP"),
    ]


def test_variante_de_suspensos_sai_uma_vez_so():
    prescricao, acao = colunas_com(sistemas=[["Suspenso", ["Tazocin 4,5 g EV"]]])
    assert "Tazocin 4,5 g EV" not in prescricao
    assert acao[2:-3] == [*SUSPENSOS_NA_COLUNA_3]


def test_acm_escrito_nas_infusoes_tambem_vai_para_a_coluna_3():
    prescricao, acao = colunas_com(infusoes=[["ACM", ["Precedex 200 mcg EV"]]], sistemas=[])
    assert "ACM" not in prescricao
    assert acao[2:-3] == ["ACM  ·  a princípio suspenso", "Precedex 200 mcg EV"]


def em_negrito(paragrafo):
    return [trecho.text for trecho in paragrafo.runs if trecho.text and (trecho.bold or trecho.style.font.bold)]


def test_nome_comercial_e_trecho_marcado_em_negrito(cheia):
    assert em_negrito(achar(cheia, "Rocefin")) == ["Rocefin"]
    assert em_negrito(achar(cheia, "Hyponor")) == ["Hyponor"]
    assert em_negrito(achar(cheia, "– RX")) == ["consolidação"]


# ── exame físico e intercorrências ───────────────────────────────────────────


def test_seis_quadros_do_exame_e_intercorrencias(cheia):
    embaixo = linhas(cheia)[linhas(cheia).index("EXAME FÍSICO\thora  ________") :]
    assert [linha for linha in embaixo if linha in QUADROS_DO_EXAME] == QUADROS_DO_EXAME
    assert embaixo[-1] == "INTERCORRÊNCIAS, CONDUTAS E PASSAGEM"
    for campo in ("RASS", "CAM-ICU", "PEEP", "TEC", "Diurese", "Abdome", "LPP"):
        assert any(campo in linha for linha in embaixo)


@pytest.mark.parametrize(
    "termo",
    ["CONTROLES DO PLANTÃO", "FAST HUGS", "despertar diário", "LAMG indicada", "retirar cateter", "descalonar"],
)
def test_nem_grade_de_controles_do_plantao_nem_faixa_de_bundle(cheia, termo):  # ele mandou tirar em 07/11/2026
    assert [linha for linha in linhas(cheia) if termo.lower() in linha.lower()] == []


# ── aparência ────────────────────────────────────────────────────────────────


def test_faixas_cinza_dos_titulos(cheia):
    for titulo in ("CONTROLES", "LABORATÓRIO", "PRESCRIÇÃO", "PENDÊNCIAS", "EXAMES", "EXAME FÍSICO", "INTERCORR"):
        assert fundo(achar(cheia, titulo)) == CINZA_DA_FAIXA_DE_TITULO, titulo
    for titulo in ("BALANÇO", "INFUSÕES E TERAPIAS", "POR SISTEMAS"):
        assert fundo(achar(cheia, titulo)) == CINZA_DA_FAIXA_DE_SUBTITULO, titulo


def test_quadro_do_exame_com_cabecalho_cinza(cheia):
    fundos = {celula.text: fundo_da_celula(celula) for celula in celulas_de_dentro(cheia)}
    assert {fundos[quadro] for quadro in QUADROS_DO_EXAME} == {CINZA_DA_FAIXA_DE_SUBTITULO}


def test_linha_sim_linha_nao(cheia):
    fundos = {celula.text: fundo_da_celula(celula) for celula in celulas_de_dentro(cheia)}
    cinza = CINZA_DA_LINHA_ALTERNADA
    assert [fundos[rotulo] for rotulo in ("PAS", "PAD")] == [cinza, None]
    assert [fundos[rotulo] for rotulo in ("Diurese", "BH", "Débito", "Evac.")] == [cinza, None, cinza, None]
    assert fundos["ATB"] == cinza  # a coluna de rótulos da prescrição é toda cinza
    assert [fundo(achar(cheia, linha)) for linha in ("Hb", "Na", "ClCr")] == [cinza, None, cinza]


def test_alerta_e_bh_em_caixinha(cheia):
    trechos = {trecho.text: trecho.style.name for paragrafo in paragrafos(cheia) for trecho in paragrafo.runs}
    assert trechos["1x<90"] == trechos["KDIGO 2"] == "Alerta em caixa"
    assert trechos["+80 ml"] == "Em caixa"


def test_negrito_do_paragrafo_e_da_letra_nunca_se_somam(cheia):
    """No Word, negrito no estilo do parágrafo e no da letra ao mesmo tempo se anulam."""
    somados = [
        trecho.text
        for paragrafo in paragrafos(cheia)
        for trecho in paragrafo.runs
        if paragrafo.style.font.bold and trecho.style.font.bold
    ]
    assert somados == []


def tamanho(paragrafo):
    estilo = paragrafo.style
    while estilo.font.size is None:
        estilo = estilo.base_style
    return estilo.font.size.pt


@pytest.mark.parametrize("corpo", [10, 9.5, 9])
def test_corpo_do_leito_desce_junto_com_o_rotulo(corpo):
    ficha = ficha_do_leito(leito_minimo(**CHEIA), META_DE_12_H, AjusteDaFicha(corpo=corpo))
    assert tamanho(achar(ficha, "Rocefin")) == corpo
    assert tamanho(achar(ficha, "ATB")) == corpo - 1
    assert tamanho(achar(ficha, "LEITO")) == 8
    alerta = next(t for p in paragrafos(ficha) for t in p.runs if t.text == "KDIGO 2")
    assert alerta.style.font.size.pt == corpo - 1


def test_denso_tira_o_ar_entre_as_linhas():
    normal = achar(ficha_do_leito(leito_minimo(**CHEIA), META_DE_12_H), "BALANÇO").paragraph_format
    denso = achar(
        ficha_do_leito(leito_minimo(**CHEIA), META_DE_12_H, AjusteDaFicha(denso=True)), "BALANÇO"
    ).paragraph_format
    assert normal.space_before is None  # o espaço é o do estilo
    assert (denso.space_before.pt, denso.space_after.pt, denso.line_spacing) == (2, 0.5, 1.0)


def test_denso_do_json_vence_o_ajuste():
    leito = leito_minimo(ficha=FICHA | {"denso": False})
    ficha = ficha_do_leito(leito, meta_minima(), AjusteDaFicha(denso=True))
    assert achar(ficha, "BALANÇO").paragraph_format.space_before is None


def test_linhas_de_anotacao_e_de_intercorrencias_seguem_o_ajuste():
    def pautas(ajuste):
        ficha = ficha_do_leito(leito_minimo(), meta_minima(), ajuste)
        return sum(paragrafo.style.name.startswith("Linha de anotação") for paragrafo in paragrafos(ficha))

    assert pautas(AjusteDaFicha(linhas_de_anotacao=9)) == 9 + 6
    assert pautas(AjusteDaFicha(linhas_de_anotacao=0, exame_compacto=True)) == 4


# ── arquivo ──────────────────────────────────────────────────────────────────


def test_varios_leitos_cada_um_na_sua_folha_e_no_seu_ajuste(tmp_path):
    leitos = [leito_minimo(**CHEIA | {"leito": numero}) for numero in ("01", "02")]
    ajustes = {"02": AjusteDaFicha(corpo=9)}
    caminho = gerar_word_da_ficha(Plantao(meta=META_DE_12_H, leitos=leitos), tmp_path / "ficha.docx", ajustes)
    corpos = [tamanho(p) for p in paragrafos(Document(str(caminho))) if p.text.startswith("Rocefin")]
    assert corpos == [10, 9]
    assert conferir_word(caminho, evolucao=False) == []
    (pdf,) = converter_para_pdf([caminho], tmp_path)
    folhas = texto_das_paginas(pdf)
    assert [folha.split()[:2] for folha in folhas] == [["LEITO", "01"], ["LEITO", "02"]]
    assert "INTERCORRÊNCIAS, CONDUTAS E PASSAGEM" in folhas[0].splitlines()  # o título cabe numa linha


def test_sinal_de_xml_e_marca_do_modelo_no_texto_saem_como_foram_escritos():
    pendencia = "K < 3,5 & Mg {{ leito }} {% if %}"
    ficha = ficha_do_leito(leito_minimo(ficha=FICHA | {"vigiar": [pendencia]}), meta_minima())
    assert colunas(ficha)[2][1] == f"□  {pendencia}"


@pytest.mark.parametrize("campos", [CHEIA, {}], ids=["cheia", "sem prescrição nem balanço"])
def test_celula_termina_em_paragrafo_e_nenhuma_tabela_sai_sem_linha(campos):
    """Sem isso o Word acusa arquivo corrompido, e o LibreOffice não avisa."""
    corpo = ficha_do_leito(leito_minimo(**campos), META_DE_12_H).element.body
    assert all(celula[-1].tag == qn("w:p") for celula in corpo.iter(qn("w:tc")))
    assert all(tabela.find(qn("w:tr")) is not None for tabela in corpo.iter(qn("w:tbl")))


def test_so_caractere_que_a_fonte_do_corpo_desenha(cheia):
    """O que falta na fonte sai numa de reserva, mais larga, e a ficha passa de uma folha em outro computador."""
    if not shutil.which("fc-match"):
        pytest.skip("sem fontconfig")
    comando = ["fc-match", "-f", "%{family}|%{charset}", "Liberation Serif"]
    familia, _, faixas = subprocess.run(comando, capture_output=True, text=True, check=True).stdout.partition("|")
    if "Liberation Serif" not in familia:
        pytest.skip("sem Liberation Serif, que tem as medidas da Times New Roman")
    limites = [[int(ponta, 16) for ponta in faixa.split("-")] for faixa in faixas.split()]
    fora = {c for c in "".join(linhas(cheia)) if not c.isspace() and not any(f[0] <= ord(c) <= f[-1] for f in limites)}
    assert fora == set()


def test_marcas_do_modelo_batem_com_o_contexto():
    leito = leito_minimo(**CHEIA)
    contexto = contexto_do_leito(leito, META_DE_12_H, calcular_leito(leito, META_DE_12_H), AjusteDaFicha())
    modelo = DocxTemplate(MODELO)
    assert modelo.get_undeclared_template_variables() == {"leitos"}
    modelo.init_docx()
    marcas = Environment().parse(modelo.patch_xml(modelo.get_xml())).find_all(nodes.Getattr)
    usadas = {marca.attr for marca in marcas if isinstance(marca.node, nodes.Name) and marca.node.name == "leito"}
    assert usadas == set(contexto)


def test_modelo_sem_dado_de_paciente():
    propriedades = DocxTemplate(MODELO).get_docx().core_properties
    assert (propriedades.author, propriedades.last_modified_by, propriedades.comments) == ("", "", "")
    textos = " ".join(paragrafo.text for paragrafo in paragrafos(DocxTemplate(MODELO).get_docx()))
    assert not re.search(r"\d{2}/\d{2}", textos)
