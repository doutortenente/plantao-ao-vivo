"""Planilha de exames da internação, a partir do painel de exames."""

import json

from openpyxl import load_workbook
from typer.testing import CliRunner

from plantao.exames.planilha_de_exames import gerar_planilha_de_exames
from plantao.linha_de_comando import app


def exame(nome, serie, sigla="", unidade=""):
    return {"nome": nome, "sigla": sigla, "unidade": unidade, "referencia": "", "serie": serie}


def painel(*exames, **do_paciente):
    paciente = {"leito": "09", "nome": "PACIENTE FICTICIO", "desde": "2029-12-30", "exames": list(exames)}
    return {
        "gerado_em": "2030-01-10T15:04:00.000Z",
        "referencia": "2030-01-10T15:04:00.000Z",
        "pacientes": [paciente | {"culturas": [], "pendentes": []} | do_paciente],
    }


def gerar(tmp_path, dados):
    arquivo = tmp_path / "exames.xlsx"
    ficaram_fora = gerar_planilha_de_exames(dados, arquivo)
    livro = load_workbook(arquivo)
    return livro, ficaram_fora


def linhas_da_aba(aba):
    """{(rótulo, unidade): valores das coletas}, até as culturas; o grupo entra na chave quando o rótulo repete."""
    linhas = {}
    for celulas in aba.iter_rows(min_row=5, values_only=True):
        if celulas[0] == "CULTURAS":
            break
        if celulas[0]:
            linhas.setdefault((celulas[0], celulas[1]), [v for v in celulas[2:] if v is not None])
    return linhas


def secao(aba, titulo):
    coluna = [celula.value for celula in aba["A"]]
    inicio = coluna.index(titulo) + 1
    fim = coluna.index(None, inicio) if None in coluna[inicio:] else len(coluna)
    return coluna[inicio:fim]


def coletas_do_cabecalho(aba):
    return [celula.value for celula in aba[4][2:] if celula.value]


def test_uma_coluna_por_coleta_em_ordem_mesmo_na_virada_do_ano(tmp_path):
    livro, _ = gerar(
        tmp_path,
        painel(
            exame("UREIA", "35,0 (31/12 23:50) | 41,5 (02/01 00:10)", "UR", "mg/dL"),
            exame("CREATININA", "1,3 (01/01 06:00)", "CR", "mg/dL"),
        ),
    )
    aba = livro["L09 Paciente"]
    assert coletas_do_cabecalho(aba) == ["31/12\n23:50", "01/01\n06:00", "02/01\n00:10"]
    assert linhas_da_aba(aba)["Ureia", "mg/dL"] == [35, 41.5]
    assert aba["A1"].value == "LEITO 09  ·  PACIENTE FICTICIO"
    assert "DIH (censo): 30/12/2029  ·  busca desde 30/12/2029  ·  3 coletas" in aba["A2"].value


def test_resumo_conta_coletas_culturas_e_pendentes(tmp_path):
    dados = painel(
        exame("UREIA", "35,0 (31/12 23:50) | 41,5 (02/01 00:10)", "UR"),
        culturas=[
            {"coleta": "01/01 08:00", "liberado": "03/01 09:00", "exame": "HEMOCULTURA", "resultado": "negativa"}
        ],
        pendentes=[{"coleta": "05/01 08:00", "exames": ["ACIDO FOLICO"]}],
    )
    dados["plantao"] = "UTI 9 · plantão noturno 10/01/2030"
    livro, _ = gerar(tmp_path, dados)
    resumo = livro["Resumo"]
    assert resumo["A1"].value == "EXAMES DA INTERNAÇÃO · UTI 9 · plantão noturno 10/01/2030"
    assert "consulta de 10/01/2030 15:04 (UTC)" in resumo["A2"].value
    assert [celula.value for celula in resumo[5]] == [
        *("09", "PACIENTE FICTICIO", "30/12/2029", 2),
        *("31/12/29 23:50", "02/01/30 00:10", 1, 1),
    ]


def test_leitos_em_ordem_e_nome_curto_na_aba(tmp_path):
    dados = painel(nome_curto="Sobrenome")
    dados["pacientes"] += painel(leito="02", nome="OUTRA PESSOA")["pacientes"]
    livro, _ = gerar(tmp_path, dados)
    assert livro.sheetnames == ["Resumo", "L02 Outra", "L09 Sobrenome"]


def test_leito_sem_exame_sai_com_as_linhas_fixas_e_sem_coluna(tmp_path):
    livro, _ = gerar(tmp_path, painel())
    aba = livro["L09 Paciente"]
    assert coletas_do_cabecalho(aba) == []
    assert ("Creatinina", "mg/dL") in linhas_da_aba(aba)
    assert ("TGO", "U/L") not in linhas_da_aba(aba)
    assert secao(aba, "CULTURAS") == ["sem registro"]
    assert secao(aba, "PENDENTES NO SITE") == ["nenhum"]
    assert [celula.value for celula in livro["Resumo"][5]][3:6] == [0, None, None]


def test_neutrofilos_sao_a_soma_de_bastoes_e_segmentados(tmp_path):
    coleta = "(10/01 00:20)"
    livro, _ = gerar(
        tmp_path,
        painel(
            exame("Bastonetes (HEMOGRAMA)", f"2 {coleta}", "BAST", "%"),
            exame("Segmentados (HEMOGRAMA)", f"81 {coleta} | 70 (10/01 09:00)", "SEG", "%"),
            exame("Bastonetes (abs) (HEMOGRAMA)", f"206 {coleta}", unidade="/mm3"),
            exame("Segmentados (abs) (HEMOGRAMA)", f"8.343 {coleta}", unidade="/mm3"),
        ),
    )
    linhas = linhas_da_aba(livro["L09 Paciente"])
    assert linhas["Neutrófilos", "%"] == [83]  # sem bastões às 09 h, sem soma
    assert linhas["Neutrófilos", "/mm³"] == [8549]


def test_duas_gasometrias_da_mesma_coleta_ficam_em_duas_colunas(tmp_path):
    coleta = "(10/01 05:40)"
    livro, _ = gerar(
        tmp_path,
        painel(
            exame("pH (GASOMETRIA STAT)", f"7,456 {coleta}", "pH"),
            exame("pO2 (GASOMETRIA STAT)", f"60,0 {coleta}", "pO2", "mmHg"),
            exame("pH (GASOMETRIA STAT)", f"7,456 {coleta}", "pH"),
            exame("pO2 (GASOMETRIA STAT)", f"60,1 {coleta}", "pO2", "mmHg"),
        ),
    )
    aba = livro["L09 Paciente"]
    assert coletas_do_cabecalho(aba) == ["10/01\n05:40", "10/01\n05:40"]
    linhas = linhas_da_aba(aba)
    assert linhas["Tipo", None] == ["V", "A"]  # pO2 até 60 é venosa
    assert linhas["pH", None] == [7.456, 7.456]
    assert livro["Resumo"]["D5"].value == 1


def test_numero_vira_numero_e_o_resto_fica_como_no_laudo(tmp_path):
    coleta = "(10/01 00:20)"
    livro, _ = gerar(
        tmp_path,
        painel(
            exame("Plaquetas (HEMOGRAMA)", f"250.000 {coleta}", "PLAQ", "/mm3"),
            exame("INR (TEMPO DE ATIVIDADE DA PROTROMBINA)", f"1.03 {coleta}", "INR"),
            exame("TROPONINA", f"< 0,01 {coleta}", "Troponina", "ng/mL"),
            exame("Densidade (URINA TIPO I)", f"1.010 {coleta}"),
        ),
    )
    aba = livro["L09 Paciente"]
    linhas = linhas_da_aba(aba)
    assert linhas["Plaquetas", "/mm³"] == [250000]
    assert linhas["INR", None] == [1.03]
    assert linhas["Troponina", "ng/mL"] == ["< 0,01"]
    assert linhas["Densidade", None] == [1.01]
    formatos = {linha[0].value: linha[2].number_format for linha in aba.iter_rows(min_row=5) if linha[0].value}
    assert (formatos["Plaquetas"], formatos["INR"], formatos["Densidade"]) == ("#,##0", "0.00", "0.000")


def test_unidade_do_laudo_vale_mais_que_a_da_tabela(tmp_path):
    livro, _ = gerar(tmp_path, painel(exame("TROPONINA", "12 (10/01 00:20)", "Troponina", "pg/mL")))
    assert ("Troponina", "pg/mL") in linhas_da_aba(livro["L09 Paciente"])


def test_urina_nao_se_mistura_com_o_sangue_e_junta_os_dois_resultados(tmp_path):
    coleta = "(10/01 00:20)"
    livro, _ = gerar(
        tmp_path,
        painel(
            exame("Leucócitos (HEMOGRAMA)", f"10.300 {coleta}", "LEUCO", "/mm3"),
            exame("Leucócitos (URINA TIPO I)", f"+++ {coleta}"),
            exame("Leucócitos (URINA TIPO I)", f"2.703.000 {coleta}", unidade="/mL"),
            exame("pH (URINA TIPO I)", f"7,0 {coleta}"),
        ),
    )
    linhas = linhas_da_aba(livro["L09 Paciente"])
    assert linhas["Leucócitos", "/mm³"] == [10300]
    assert linhas["Leucócitos", "/mL"] == ["+++ / 2.703.000"]
    assert linhas["pH", None] == []  # a linha do pH da gasometria vem antes e segue vazia


def test_exame_sem_linha_propria_vai_para_outros_com_o_nome_do_laudo(tmp_path):
    coleta = "(10/01 00:20)"
    livro, ficaram_fora = gerar(
        tmp_path,
        painel(
            exame("CÁLCIO IÔNICO [máquina]", f"0,30 {coleta}", unidade="mmol/L"),
            exame("SODIO URINARIO", f"40 {coleta}", unidade="mmol/L"),
        ),
    )
    linhas = linhas_da_aba(livro["L09 Paciente"])
    assert linhas["CÁLCIO IÔNICO [máquina]", "mmol/L"] == [0.3]
    assert linhas["SODIO URINARIO", "mmol/L"] == [40]
    assert linhas["Ca iônico", "mmol/L"] == []
    assert ficaram_fora == []


def test_item_extra_do_hemograma_e_do_gasometro_fica_fora_e_e_avisado(tmp_path):
    coleta = "(10/01 00:20)"
    livro, ficaram_fora = gerar(
        tmp_path,
        painel(exame("VCM (HEMOGRAMA)", f"90 {coleta}"), exame("Na (GASOMETRIA STAT)", f"150 {coleta}")),
    )
    assert linhas_da_aba(livro["L09 Paciente"])["Na", "mmol/L"] == []
    assert ficaram_fora == ["VCM (HEMOGRAMA)", "Na (GASOMETRIA STAT)"]


def test_culturas_em_ordem_com_o_germe_do_antibiograma_no_resultado(tmp_path):
    culturas = [
        {"coleta": "05/01 08:00", "liberado": None, "exame": "HEMOCULTURA", "resultado": "Resultado: negativa"},
        {
            "coleta": "31/12 08:00",
            "liberado": "03/01 09:00",
            "exame": "ANTIBIOGRAMA - Bactéria",
            "resultado": "S: Droga",
        },
    ]
    livro, _ = gerar(tmp_path, painel(culturas=culturas))
    linhas = [[c.value for c in linha] for linha in livro["L09 Paciente"].iter_rows() if linha[0].value]
    inicio = linhas.index(next(linha for linha in linhas if linha[0] == "Coleta"))
    assert linhas[inicio + 1][:6] == ["31/12 08:00", "03/01 09:00", "ANTIBIOGRAMA", None, None, "Bactéria | S: Droga"]
    assert linhas[inicio + 2][:6] == ["05/01 08:00", None, "HEMOCULTURA", None, None, "Resultado: negativa"]


def test_pendentes_por_coleta_com_repetidos_e_o_que_ja_tem_resultado(tmp_path):
    dados = painel(
        exame("MAGNESIO", "2,0 (05/01 00:10)", "MG", "mg/dL"),
        culturas=[{"coleta": "06/01 08:00", "liberado": None, "exame": "ANTIBIOGRAMA - X", "resultado": "S: Y"}],
        pendentes=[{"coleta": "09/01 00:10", "exames": ["UREIA - SANGUE"]}],
        pendentes_da_internacao=[
            {"coleta": "06/01 08:00", "exames": ["ANTIBIOGRAMA", "ANTIBIOGRAMA"]},
            {"coleta": "05/01 00:10", "exames": ["MAGNESIO - SANGUE"]},
            {"coleta": "09/01 00:10", "exames": ["UREIA - SANGUE"]},
            {"coleta": "09/01 00:10", "exames": ["MAGNESIO - SANGUE"]},
        ],
    )
    livro, _ = gerar(tmp_path, dados)
    assert secao(livro["L09 Paciente"], "PENDENTES NO SITE") == [
        "05/01 00:10: MAGNESIO (já há resultado desta coleta na tabela)",
        "06/01 08:00: ANTIBIOGRAMA (x2) (já há resultado desta coleta na tabela)",
        "09/01 00:10: UREIA, MAGNESIO",
    ]


def test_texto_do_laudo_nunca_vira_formula(tmp_path):
    livro, _ = gerar(tmp_path, painel(exame("CULTURA X", "=1+1 (10/01 00:20)")))
    assert linhas_da_aba(livro["L09 Paciente"])["CULTURA X", None] == ["=1+1"]


def test_comando_planilha_exames(tmp_path):
    entrada, saida = tmp_path / "painel.json", tmp_path / "exames.xlsx"
    entrada.write_text(json.dumps(painel(exame("VCM (HEMOGRAMA)", "90 (10/01 00:20)"))), encoding="utf-8")
    rodada = CliRunner().invoke(app, ["planilha-exames", str(entrada), "--saida", str(saida)])
    assert rodada.exit_code == 0
    assert load_workbook(saida).sheetnames == ["Resumo", "L09 Paciente"]
    assert "VCM (HEMOGRAMA)" in rodada.output


def test_painel_que_nao_e_json_e_recusado(tmp_path):
    entrada = tmp_path / "painel.json"
    entrada.write_text("ERRO: entre no Banco de Resultados", encoding="utf-8")
    rodada = CliRunner().invoke(app, ["planilha-exames", str(entrada), "--saida", str(tmp_path / "x.xlsx")])
    assert rodada.exit_code == 2
    assert not (tmp_path / "x.xlsx").exists()


def test_exame_de_outro_material_nao_entra_na_linha_do_sangue(tmp_path):
    livro, _ = gerar(tmp_path, painel(exame("Leucócitos (LÍQUOR)", "5 (10/01 00:20)", unidade="/mm3")))
    linhas = linhas_da_aba(livro["L09 Paciente"])
    assert linhas["Leucócitos", "/mm³"] == []
    assert linhas["Leucócitos (LÍQUOR)", "/mm³"] == [5]
