"""`plantao gerar` nos plantões reais: mesmo código, arquivos, texto e rascunho do chat do gerador antigo."""

import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from plantao.linha_de_comando import app

pytestmark = pytest.mark.real

CODIGO_DE_SAIDA = {"noturno-19-12": 0, "diurno-20-12": 3}  # no diurno, os leitos 04 e 13 não cabem em 1 folha
FORA_DA_COMPARACAO = {"terminal.txt", "paginas", "historico"}
ALERTA_DADO = re.compile(r"\*\*Alertas\*\*\n- L\d+: ")
COMECO_DO_RELATORIO = "\nRodapé (conferir"
ALERTAS_GUARDADOS = "<!-- alertas já dados: "  # comentário que o gerador antigo não tinha; não aparece no chat


def gerar(turno: Path, saida: Path):
    rodada = CliRunner().invoke(app, ["gerar", str(turno / "plantao.json"), "--saida", str(saida)])
    assert rodada.exit_code == CODIGO_DE_SAIDA[turno.name], rodada.output
    return rodada


def nomes(pasta: Path) -> set[str]:
    return {arquivo.name for arquivo in pasta.iterdir()} - FORA_DA_COMPARACAO


def linhas_visiveis(arquivo: Path) -> list[str]:
    return [linha for linha in arquivo.read_text("utf-8").splitlines() if not linha.startswith(ALERTAS_GUARDADOS)]


def avisos_da_tela(texto: str) -> list[str]:
    """O rodapé e a conferência, sem as linhas que citam a pasta da saída."""
    _, _, depois = texto.partition(COMECO_DO_RELATORIO)
    rodape, _, conferencia = depois.partition("\n\nConferência: ")
    return [*rodape.splitlines(), conferencia.splitlines()[0]]


def test_entrega_igual_a_do_gerador_antigo_e_refeita_sem_repetir_alerta(turno_real: Path, tmp_path: Path):
    referencia = turno_real / "referencia-gerador-antigo"
    primeira = gerar(turno_real, tmp_path)
    assert nomes(tmp_path) == nomes(referencia)
    assert {png.name for png in (tmp_path / "paginas").iterdir()} == {
        png.name for png in (referencia / "paginas").iterdir()
    }
    for nome in ("evolucoes.txt", "mensagem.md"):
        assert linhas_visiveis(tmp_path / nome) == linhas_visiveis(referencia / nome)
    assert avisos_da_tela(primeira.output) == avisos_da_tela((referencia / "terminal.txt").read_text("utf-8"))

    mensagem_da_primeira = (tmp_path / "mensagem.md").read_text("utf-8")
    assert ALERTA_DADO.search(mensagem_da_primeira)
    segunda = gerar(turno_real, tmp_path)
    [anterior] = (tmp_path / "historico").iterdir()
    assert nomes(anterior) == nomes(referencia)
    assert (anterior / "mensagem.md").read_text("utf-8") == mensagem_da_primeira
    assert f"Versão anterior guardada em {anterior}. Mudou: nada no texto da evolução" in segunda.output
    mensagem_da_segunda = (tmp_path / "mensagem.md").read_text("utf-8")
    if CODIGO_DE_SAIDA[turno_real.name] == 0:
        assert "já dado(s) na entrega anterior" in mensagem_da_segunda
        assert not ALERTA_DADO.search(mensagem_da_segunda)
        gerar(turno_real, tmp_path)
        assert (tmp_path / "mensagem.md").read_text("utf-8") == mensagem_da_segunda
    else:  # a 1ª rodada foi reprovada, não chegou a ele: os alertas voltam
        assert mensagem_da_segunda == mensagem_da_primeira
