"""A rodada inteira numa pasta temporária: o código de saída, os arquivos, o histórico e o relatório."""

import json

import pytest
from clinica.leito_minimo import plantao_minimo_com_ficha
from typer.testing import CliRunner

from plantao.documentos.formato_do_papel import FOLGA_DE_MEDICAO_CM
from plantao.entrega.gerar_entrega import diferencas_por_leito, gerar_entrega
from plantao.linha_de_comando import app

EVOLUCAO, FICHA = "01-01-26-uti2-evolucoes-noturno", "01-01-26-uti2-ficha-cola-noturno"
NOTA_DE_LEITURA = "Pele ilegível."  # a validação deixa passar; a conferência do Word reprova


def ficha(**campos) -> dict:
    return {"infusoes": [], "sistemas": [], "vigiar": [], "lab": []} | campos


FICHA_QUE_NAO_CABE = ficha(vigiar=[f"Pendência número {n}" for n in range(1, 81)])


@pytest.fixture
def pasta(tmp_path):
    return tmp_path / "saida"


@pytest.fixture
def sem_libreoffice(tmp_path, monkeypatch):
    (tmp_path / "sem-programas").mkdir()
    monkeypatch.setenv("PATH", str(tmp_path / "sem-programas"))


def nomes(pasta) -> set[str]:
    return {arquivo.name for arquivo in pasta.iterdir()}


# ── recusada: nada é gerado ──────────────────────────────────────────────────


def test_leito_sem_ficha_e_recusado(pasta):
    plantao = plantao_minimo_com_ficha()
    del plantao["leitos"][0]["ficha"]
    entrega = gerar_entrega(plantao, pasta)
    assert (entrega.codigo, entrega.arquivos, entrega.erros) == (2, (), ("leito 99: falta ficha",))
    assert not pasta.exists()


def test_plantao_que_nao_passa_nas_regras_e_recusado(pasta):
    entrega = gerar_entrega(plantao_minimo_com_ficha(impressao=["1. Choque séptico (revisar)"]), pasta)
    assert (entrega.codigo, entrega.arquivos, len(entrega.erros)) == (2, (), 1)
    assert "(revisar)" in entrega.erros[0]
    assert entrega.relatorio == f"ERRO: o JSON não passou na validação:\n- {entrega.erros[0]}"
    assert not pasta.exists()


def test_recusada_nao_mexe_na_entrega_anterior(pasta):
    pasta.mkdir()
    (pasta / "mensagem.md").write_text("anterior", encoding="utf-8")
    gerar_entrega(plantao_minimo_com_ficha(impressao=["Choque (revisar)"]), pasta)
    assert nomes(pasta) == {"mensagem.md"}


@pytest.mark.usefixtures("sem_libreoffice")
def test_sem_libreoffice_o_ajuste_e_recusado(pasta):
    entrega = gerar_entrega(plantao_minimo_com_ficha(), pasta)
    assert (entrega.codigo, entrega.arquivos) == (2, ())
    assert entrega.relatorio.startswith(
        "ERRO: a ficha-cola não foi ajustada a 1 folha (--sem-ajuste gera sem medir):\n- LibreOffice não encontrado"
    )
    assert not pasta.exists()


# ── aprovada ─────────────────────────────────────────────────────────────────


def test_rodada_que_passa(pasta):
    dipirona = ficha(sistemas=[["ANALGESIA", ["Dipirona 1 g EV 6/6 h => 06-12-18-24"]]])
    entrega = gerar_entrega(plantao_minimo_com_ficha(alergia="Dipirona", ficha=dipirona), pasta)
    assert (entrega.codigo, entrega.erros) == (0, ()), entrega.relatorio
    assert entrega.arquivos == (pasta / f"{EVOLUCAO}.docx", pasta / f"{FICHA}.docx", pasta / f"{FICHA}.pdf")
    documentos = {f"{nome}.{extensao}" for nome in (EVOLUCAO, FICHA) for extensao in ("docx", "pdf")}
    assert nomes(pasta) == documentos | {"evolucoes.txt", "mensagem.md", "paginas"}
    assert nomes(pasta / "paginas") == {f"{EVOLUCAO}-1.png", f"{FICHA}-1.png"}
    assert (pasta / "evolucoes.txt").read_text(encoding="utf-8").startswith("LEITO 99 — Paciente")
    assert "ALERTA: alergia a Dipirona" in str(entrega.avisos[0])  # segurança no topo, antes dos avisos da validação
    assert f"- {entrega.avisos[0]}\n- {entrega.avisos[1]}" in entrega.relatorio
    assert "Conferência: OK" in entrega.relatorio
    assert entrega.relatorio.endswith(f"Rascunho do chat: {pasta / 'mensagem.md'}")
    assert "**Alertas**\n- L99: alergia a Dipirona" in (pasta / "mensagem.md").read_text(encoding="utf-8")


def test_refazer_guarda_a_versao_anterior_e_diz_o_que_mudou(pasta):
    gerar_entrega(plantao_minimo_com_ficha(impressao=["Choque séptico."]), pasta, ajustar=False)
    primeira = (pasta / f"{FICHA}.docx").read_bytes()
    entrega = gerar_entrega(plantao_minimo_com_ficha(impressao=["Choque em melhora."]), pasta, ajustar=False)
    [anterior] = (pasta / "historico").iterdir()
    assert (anterior / f"{FICHA}.docx").read_bytes() == primeira
    assert nomes(anterior) == nomes(pasta) - {"historico", "paginas"}
    assert (
        f"\nVersão anterior guardada em {anterior}. Mudou: L99 (2 linha(s))\n"
        "  L99:\n    -1. Choque séptico.\n    +1. Choque em melhora.\n"
    ) in entrega.relatorio


# ── reprovada ────────────────────────────────────────────────────────────────


def test_erro_na_conferencia_reprova(pasta):
    entrega = gerar_entrega(plantao_minimo_com_ficha(impressao=[NOTA_DE_LEITURA]), pasta, ajustar=False)
    assert (entrega.codigo, entrega.arquivos, len(entrega.erros)) == (4, (), 1), entrega.relatorio
    assert "nota de leitura no texto" in entrega.erros[0]
    assert f"Conferência: 1 erro(s)\n- ERRO: {entrega.erros[0]}" in entrega.relatorio
    assert "**Não entregar ainda" in (pasta / "mensagem.md").read_text(encoding="utf-8")
    assert (pasta / f"{EVOLUCAO}.docx").exists()


def test_leito_que_nao_cabe_em_uma_folha(pasta):  # e isso vence o erro da conferência
    plantao = plantao_minimo_com_ficha(impressao=[NOTA_DE_LEITURA], ficha=FICHA_QUE_NAO_CABE)
    entrega = gerar_entrega(plantao, pasta)
    assert (entrega.codigo, entrega.arquivos) == (3, ()), entrega.relatorio
    assert entrega.erros[-1] == "leito 99 não coube em 1 folha"
    assert "ERRO: leito(s) 99 não couberam em 1 folha nem em 9 pt" in entrega.relatorio
    assert "- leito 99 não coube em 1 folha\n" in (pasta / "mensagem.md").read_text(encoding="utf-8")


def test_sem_ajuste_a_folha_que_estoura_e_reprovada(pasta):
    entrega = gerar_entrega(plantao_minimo_com_ficha(ficha=FICHA_QUE_NAO_CABE), pasta, ajustar=False)
    assert (entrega.codigo, entrega.arquivos) == (4, ()), entrega.relatorio
    assert entrega.erros[-1].startswith(f"com a folga de medição de {FOLGA_DE_MEDICAO_CM:g} cm")
    assert f"- ERRO: {entrega.erros[-1]}" in entrega.relatorio


@pytest.mark.usefixtures("sem_libreoffice")
def test_sem_libreoffice_e_sem_ajuste_gera_os_word_e_reprova(pasta):
    entrega = gerar_entrega(plantao_minimo_com_ficha(), pasta, ajustar=False)
    assert (entrega.codigo, entrega.arquivos) == (4, ()), entrega.relatorio
    assert "sem PDF não dá para contar as folhas" in entrega.erros[0]
    assert "\nAVISO: LibreOffice não encontrado" in entrega.relatorio
    mensagem = (pasta / "mensagem.md").read_text(encoding="utf-8")
    assert mensagem.startswith(
        f"Saíram a evolução e a ficha-cola de 1 leito ({EVOLUCAO}.docx, {FICHA}.docx, {FICHA}.pdf); "
        "2 itens para conferir.\n\n"
        "**Não entregar ainda: a conferência achou erro**\n"
        f"- {entrega.erros[0]}\n\n"
    )
    assert nomes(pasta) == {f"{EVOLUCAO}.docx", f"{FICHA}.docx", "evolucoes.txt", "mensagem.md"}


# ── diferença entre versões ────────────────────────────────────────────────────


def test_diferenca_so_dos_leitos_que_mudaram():
    antes = "LEITO 01 — A\nPAS: 1\n\nLEITO 02 — B\nPAS: 5\n\nLEITO 03 — C\n"
    depois = "LEITO 01 — A\nPAS: 2\n\nLEITO 02 — B\nPAS: 5\n\nLEITO 04 — D\n"
    assert diferencas_por_leito(antes, depois) == {
        "01": ["-PAS: 1", "+PAS: 2"],
        "04": ["+LEITO 04 — D"],
        "03": ["-LEITO 03 — C"],
    }


# ── comando ──────────────────────────────────────────────────────────────────


def rodar(tmp_path, plantao: object, *opcoes: str):
    arquivo = tmp_path / "plantao.json"
    arquivo.write_text(plantao if isinstance(plantao, str) else json.dumps(plantao), encoding="utf-8")
    return CliRunner().invoke(app, ["gerar", str(arquivo), "--saida", str(tmp_path / "saida"), *opcoes])


def test_comando_gerar_sai_0_e_mostra_o_relatorio(tmp_path):
    rodada = rodar(tmp_path, plantao_minimo_com_ficha(), "--sem-ajuste")
    assert rodada.exit_code == 0, rodada.output
    assert "Conferência: OK" in rodada.output
    assert (tmp_path / "saida" / f"{EVOLUCAO}.docx").exists()
    assert (tmp_path / "saida" / f"{FICHA}.pdf").exists()


@pytest.mark.parametrize(
    ("plantao", "na_tela"),
    [
        ({"meta": {}, "leitos": []}, "nenhum leito no JSON"),
        (["nem é um plantão"], "o plantão tem de ser um objeto"),
        ("{", "o arquivo não é um JSON válido (linha 1, coluna 2)"),
    ],
)
def test_comando_gerar_sai_2_com_json_ruim(tmp_path, plantao, na_tela):
    rodada = rodar(tmp_path, plantao)
    assert rodada.exit_code == 2
    assert na_tela in rodada.output
    assert not (tmp_path / "saida").exists()


@pytest.mark.parametrize("comando", ["gerar", "validar"])
def test_json_que_nao_esta_em_utf_8_sai_2(tmp_path, comando):
    arquivo = tmp_path / "plantao.json"
    em_json = json.dumps(plantao_minimo_com_ficha(hd="Pneumonia à direita"), ensure_ascii=False)
    arquivo.write_bytes(em_json.encode("cp1252"))
    rodada = CliRunner().invoke(app, [comando, str(arquivo)])
    assert (rodada.exit_code, rodada.output) == (2, f"{arquivo.name} não está em UTF-8: salve de novo em UTF-8\n")


def test_comando_gerar_sai_4_quando_a_conferencia_reprova(tmp_path):
    rodada = rodar(tmp_path, plantao_minimo_com_ficha(impressao=[NOTA_DE_LEITURA]), "--sem-ajuste")
    assert rodada.exit_code == 4
    assert "Conferência: 1 erro(s)" in rodada.output


def test_todos_os_subcomandos_respondem():
    ajuda = CliRunner().invoke(app, ["--help"]).output
    comandos = ["gerar", "validar", "admissao", "organizar-material", "serie-72h", "planilha-exames"]
    assert [comando for comando in comandos if comando not in ajuda] == []
    assert {CliRunner().invoke(app, [comando, "--help"]).exit_code for comando in comandos} == {0}
