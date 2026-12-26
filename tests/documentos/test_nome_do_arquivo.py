"""Nome dos arquivos da entrega."""

import pytest
from clinica.leito_minimo import meta_minima

from plantao.documentos.nome_do_arquivo import nome_do_arquivo


@pytest.mark.parametrize(
    ("meta", "classe", "extensao", "nome"),
    [
        ({"turno": "diurno"}, "evolucoes", "docx", "01-01-26-uti2-evolucoes-diurno.docx"),
        ({"turno": " Noturno "}, "ficha-cola", "pdf", "01-01-26-uti2-ficha-cola-noturno.pdf"),
        ({"turno": "diurno estendido"}, "evolucoes", "docx", "01-01-26-uti2-evolucoes-diurno-estendido.docx"),
        ({"turno": " "}, "evolucoes", "docx", "01-01-26-uti2-evolucoes.docx"),
        ({"data": "31/02/2026"}, "evolucoes", "docx", "31-02-2026-uti2-evolucoes-noturno.docx"),
    ],
)
def test_nome_do_arquivo_tem_data_unidade_classe_e_turno(meta, classe, extensao, nome):
    assert nome_do_arquivo(meta_minima(**meta), classe, extensao) == nome
