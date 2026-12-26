"""A planilha de exames entregue, relida e gerada de novo, sai igual célula a célula."""

import pytest
from openpyxl import load_workbook
from planilha_para_painel import planilha_para_painel

from plantao.exames.painel_de_exames import PainelDaInternacao
from plantao.exames.planilha_de_exames import gerar_planilha_de_exames

PLANILHAS_ENTREGUES = (
    "19-12-26-uti2-not/outputs/19-12-26-uti2-exames-internacao.xlsx",
    "19-12-26-uti2-not/20-12-26-uti2-diurno/outputs/20-12-26-uti2-exames-internacao.xlsx",
)


def valores(aba):
    return {
        celula.coordinate: celula.value for linha in aba.iter_rows() for celula in linha if celula.value is not None
    }


def formato(aba):
    """O que se vê e se imprime: cor de fundo, negrito, tamanho, alinhamento, formato do número e larguras."""
    celulas = {}
    for linha in aba.iter_rows():
        for celula in linha:
            if celula.value is not None:
                fundo = celula.fill.fgColor.rgb[-6:] if celula.fill.fill_type else None
                fonte = celula.font
                cor = fonte.color.rgb[-6:] if fonte.color and isinstance(fonte.color.rgb, str) else "000000"
                celulas[celula.coordinate] = (
                    *(fundo, bool(fonte.b), bool(fonte.i), fonte.sz or 11, cor, celula.number_format),
                    *(celula.alignment.horizontal or "general", bool(celula.alignment.wrap_text)),
                    celula.border.left.style,
                )
    return celulas


def larguras(aba):
    return [aba.column_dimensions[letra].width for letra in ("A", "B", "C")]


def alturas(aba):
    return {linha: aba.row_dimensions[linha].height or 15 for linha in range(1, aba.max_row + 1)}


@pytest.mark.real
@pytest.mark.parametrize("entregue", PLANILHAS_ENTREGUES, ids=["noturno", "diurno"])
def test_planilha_entregue_relida_e_gerada_de_novo_sai_igual(entregue, pasta_dos_plantoes_reais, tmp_path):
    gerada = tmp_path / "exames.xlsx"
    painel = PainelDaInternacao.model_validate(planilha_para_painel(pasta_dos_plantoes_reais / entregue))
    ficaram_fora = gerar_planilha_de_exames(painel, gerada)
    nova, antiga = load_workbook(gerada), load_workbook(pasta_dos_plantoes_reais / entregue)
    assert ficaram_fora == []
    assert nova.sheetnames == antiga.sheetnames
    for aba_nova, aba_antiga in zip(nova, antiga, strict=True):
        assert valores(aba_nova) == valores(aba_antiga), aba_nova.title
        assert formato(aba_nova) == formato(aba_antiga), aba_nova.title
        assert larguras(aba_nova) == pytest.approx(larguras(aba_antiga), abs=0.1)
        assert alturas(aba_nova) == alturas(aba_antiga), aba_nova.title
        assert aba_nova.freeze_panes == aba_antiga.freeze_panes
        assert (aba_nova.page_setup.orientation or "portrait") == (aba_antiga.page_setup.orientation or "portrait")
        assert aba_nova.sheet_view.showGridLines == aba_antiga.sheet_view.showGridLines
        assert {str(m) for m in aba_nova.merged_cells.ranges} == {str(m) for m in aba_antiga.merged_cells.ranges}
