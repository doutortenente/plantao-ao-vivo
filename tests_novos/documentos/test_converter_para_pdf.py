"""Word para PDF em lote, com um só processo do LibreOffice."""

import os
import subprocess
import time
from pathlib import Path

import pytest
from docx import Document

from plantao.documentos.converter_para_pdf import ConversaoFalhou, converter_para_pdf
from plantao.documentos.paginas_do_pdf import texto_das_paginas


def _word(caminho: Path, texto: str) -> Path:
    documento = Document()
    documento.add_paragraph(texto)
    documento.save(str(caminho))
    return caminho


def _soffice_falso(pasta: Path, corpo: str) -> str:
    """PATH em que o `soffice` é um script de teste."""
    pasta.mkdir()
    falso = pasta / "soffice"
    falso.write_text(f"#!/bin/sh\n{corpo}\n", encoding="utf-8")
    falso.chmod(0o755)
    return f"{pasta}{os.pathsep}{os.environ['PATH']}"


def test_converte_varios_na_ordem_pedida_com_um_processo_so(tmp_path, monkeypatch):
    chamadas = []
    abrir = subprocess.Popen

    def contar(comando, **opcoes):
        chamadas.append(comando)
        return abrir(comando, **opcoes)

    monkeypatch.setattr(subprocess, "Popen", contar)
    segundo, primeiro = _word(tmp_path / "b.docx", "texto do b"), _word(tmp_path / "a.docx", "texto do a")

    pdfs = converter_para_pdf([segundo, primeiro], tmp_path / "pdf")

    assert pdfs == [tmp_path / "pdf" / "b.pdf", tmp_path / "pdf" / "a.pdf"]
    assert ["texto do b" in texto_das_paginas(pdfs[0])[0], "texto do a" in texto_das_paginas(pdfs[1])[0]] == [True] * 2
    assert len(chamadas) == 1


def test_lista_vazia_nao_chama_o_libreoffice(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "")
    assert converter_para_pdf([], tmp_path) == []


def test_sem_libreoffice_o_erro_diz_o_que_instalar(tmp_path, monkeypatch):
    arquivo = _word(tmp_path / "a.docx", "x")
    monkeypatch.setenv("PATH", "")
    with pytest.raises(ConversaoFalhou, match="LibreOffice"):
        converter_para_pdf([arquivo], tmp_path)


def test_pdf_que_nao_saiu_e_erro_e_o_antigo_nao_passa_por_novo(tmp_path, monkeypatch):
    """O soffice sai com código 0 mesmo quando não converte."""
    monkeypatch.setenv("PATH", _soffice_falso(tmp_path / "bin", "echo 'sem conversão' >&2; exit 0"))
    arquivo = _word(tmp_path / "a.docx", "x")
    (tmp_path / "a.pdf").write_bytes(b"versao anterior")
    with pytest.raises(ConversaoFalhou, match=r"a\.docx.*sem conversão"):
        converter_para_pdf([arquivo], tmp_path)


def test_arquivo_que_nao_existe_e_erro(tmp_path):
    with pytest.raises(ConversaoFalhou, match=r"falta\.docx"):
        converter_para_pdf([tmp_path / "falta.docx"], tmp_path)


def test_dois_arquivos_que_dariam_o_mesmo_pdf_sao_recusados(tmp_path):
    (tmp_path / "outra").mkdir()
    iguais = [_word(tmp_path / "a.docx", "x"), _word(tmp_path / "outra" / "a.docx", "y")]
    with pytest.raises(ConversaoFalhou, match="mesmo nome"):
        converter_para_pdf(iguais, tmp_path / "pdf")


def test_passou_do_limite_para_o_processo_e_os_filhos_dele(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", _soffice_falso(tmp_path / "bin", "sleep 30 & wait"))
    inicio = time.monotonic()
    with pytest.raises(ConversaoFalhou, match="1 s"):
        converter_para_pdf([_word(tmp_path / "a.docx", "x")], tmp_path, limite_s=1)
    assert time.monotonic() - inicio < 10
