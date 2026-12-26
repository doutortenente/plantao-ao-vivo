"""O que seria sobrescrito vai para historico/<data-hora>/, e nenhuma versão guardada se perde."""

from pathlib import Path

from plantao.documentos.guardar_versao_anterior import guardar_versao_anterior


def nomes(pasta: Path) -> set[str]:
    return {arquivo.name for arquivo in pasta.iterdir()}


def test_guarda_so_o_que_existe(tmp_path):
    (tmp_path / "x.docx").write_text("v1")
    historico = guardar_versao_anterior(tmp_path, ["x.docx", "nao-existe.pdf"])
    assert historico.parent == tmp_path / "historico"
    assert nomes(historico) == {"x.docx"}
    assert nomes(tmp_path) == {"historico"}


def test_nada_para_guardar_nao_cria_pasta(tmp_path):
    assert guardar_versao_anterior(tmp_path, ["x.docx"]) is None
    assert nomes(tmp_path) == set()


def test_versoes_guardadas_em_seguida_nao_se_sobrescrevem(tmp_path):
    for versao in ("v1", "v2", "v3"):
        (tmp_path / "x.docx").write_text(versao)
        guardar_versao_anterior(tmp_path, ["x.docx"])
    assert {arquivo.read_text() for arquivo in tmp_path.glob("historico/*/x.docx")} == {"v1", "v2", "v3"}
