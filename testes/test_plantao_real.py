"""Gera os documentos dos três plantões reais e compara com o que o médico entregou. Nenhum dado aqui é inventado."""
import json
import os
import re
import shutil
from collections import Counter
from collections.abc import Callable
from hashlib import file_digest
from pathlib import Path

import duckdb
import pymupdf
import pytest

from pipeline_do_plantao.calcular_regras_com_dbt import calcular
from pipeline_do_plantao.carregar_leitura_no_banco import carregar
from pipeline_do_plantao.comandos import gerar_documentos
from pipeline_do_plantao.conferir_leitura import ler_pasta
from pipeline_do_plantao.escolher_banco import PASTA_DOS_DADOS, abrir_pipeline
from testes.comparar_com_a_entrega import Diferenca, diferencas, ler_diferencas, texto_por_leito_e_secao
from testes.conftest import PLANTOES

P15, P19, P20 = PLANTOES
EXAMES_DE_20_12 = "20-12-26-uti2-exames-internacao.xlsx"
O_QUE_PROVA = {
    "evolucao": "Prova a leitura e a conta: sinais vitais, flags, janela, balanço, débito, doses de bomba e dia de UTI."
                " Prova só a conta: dia de antibiótico, série e corte de 36 h dos exames (as coletas vieram da "
                "planilha entregue, não do laudo). É circular, porque o texto da leitura foi copiado da entrega: exame "
                "físico, eventos, impressão e plano; ali só se provam numeração, negrito e pontuação. Linha aceita "
                "como formato_completo_do_medico foi reescrita por ele e não prova nada.",
    "ficha": "Prova a leitura e a conta: controles, balanço, débito e doses de bomba. Prova só a conta: dia de "
             "antibiótico, exames de 72 h e clearance (as coletas vieram da planilha entregue, não do laudo). É "
             "circular, porque o texto da leitura foi copiado da entrega: hipóteses, dispositivos, prescrição e "
             "pendências; ali só se provam pontuação, quebra e encaixe em 1 folha.",
    "admissao": "É circular: a leitura foi copiada da própria admissão entregue. Só se provam numeração, negrito, "
                "pontuação e quebra.",
    "planilha": "É circular: os exames da leitura foram copiados da própria planilha entregue. Só se provam layout, "
                "ordem, formato e contagem.",
}


@pytest.fixture(scope="session", autouse=True)
def entregas_antes(pasta_dos_plantoes: Path) -> dict[str, dict[str, str]]:
    """Automática para rodar antes da primeira geração, seja qual for o primeiro teste."""
    return {plantao: _sha256_por_arquivo(pasta_dos_plantoes / plantao / "outputs") for plantao in PLANTOES}


@pytest.fixture
def banco_novo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    banco = tmp_path / "banco.duckdb"
    monkeypatch.setenv("ALVO_DO_BANCO", "local")
    monkeypatch.setenv("ARQUIVO_DO_BANCO", str(banco))
    monkeypatch.delenv("MOTHERDUCK_TOKEN", raising=False)
    return banco


@pytest.mark.parametrize(("plantao", "entregue"), [
    (P15, "15-12-26-uti2-evolucoes-noturno-v3.docx"),  # a v4 foi editada à mão
    (P19, "19-12-26-uti2-evolucoes-noturno.docx"),
    (P20, "20-12-26-uti2-evolucoes-diurno.docx"),
])
def test_evolucao_bate_com_a_entrega(
        plantao: str, entregue: str, rodar_plantao: Callable, pasta_dos_plantoes: Path) -> None:
    _conferir_com_a_entrega("evolucao", pasta_dos_plantoes / plantao, entregue, rodar_plantao(plantao).arquivos)


@pytest.mark.parametrize(("plantao", "entregue"), [
    (P15, "15-12-26-uti2-ficha-cola-noturno.pdf"),
    (P19, "19-12-26-uti2-ficha-cola-noturno.pdf"),
    (P20, "20-12-26-uti2-ficha-cola-diurno.pdf"),
])
def test_ficha_bate_com_a_entrega(
        plantao: str, entregue: str, rodar_plantao: Callable, pasta_dos_plantoes: Path) -> None:
    _conferir_com_a_entrega("ficha", pasta_dos_plantoes / plantao, entregue, rodar_plantao(plantao).arquivos)


@pytest.mark.parametrize(("plantao", "entregue"), [
    (P19, "19-12-26-uti2-admissao-leito03.docx"),
    (P20, "20-12-26-uti2-admissao-leito09.docx"),
])
def test_admissao_bate_com_a_entrega(
        plantao: str, entregue: str, rodar_plantao: Callable, pasta_dos_plantoes: Path) -> None:
    _conferir_com_a_entrega("admissao", pasta_dos_plantoes / plantao, entregue, rodar_plantao(plantao).arquivos)


@pytest.mark.parametrize(("plantao", "entregue"), [
    (P15, "15-12-26-uti2-exames-internacao-v3.xlsx"),
    (P19, "19-12-26-uti2-exames-internacao.xlsx"),
    (P20, EXAMES_DE_20_12),
])
def test_planilha_bate_com_a_entrega(
        plantao: str, entregue: str, rodar_plantao: Callable, pasta_dos_plantoes: Path) -> None:
    _conferir_com_a_entrega("planilha", pasta_dos_plantoes / plantao, entregue, rodar_plantao(plantao).arquivos)


@pytest.mark.parametrize(("plantao", "documentos"), [
    (P15, {"evolucao", "ficha"}),
    (P19, {"evolucao", "ficha", "admissao"}),
    (P20, {"evolucao", "ficha", "admissao"}),
])
def test_formato_dos_word(plantao: str, documentos: set[str], rodar_plantao: Callable) -> None:
    rodada = rodar_plantao(plantao)
    assert rodada.codigo == 0, rodada.erros

    ficha = next(arquivo for arquivo in rodada.arquivos if arquivo.suffix == ".pdf")
    with duckdb.connect(ficha.parents[1] / "banco.duckdb") as banco:  # o conftest põe o banco ao lado da saída
        assert banco.sql("select count(*) from falhas.erro_formato_dos_documentos").fetchall() == [(0,)]
        conferidos = banco.sql(
            "select distinct documento from bruto.formato_dos_documentos where elemento = 'trecho'").fetchall()
        leitos = banco.sql("select count(*) from documentos.documento_ficha_cabecalho").fetchall()
    assert {documento for (documento,) in conferidos} == documentos
    with pymupdf.open(ficha) as folhas:
        assert [(folhas.page_count,)] == leitos


@pytest.mark.parametrize("plantao", PLANTOES)
def test_a_entrega_real_nao_muda(plantao: str, rodar_plantao: Callable, pasta_dos_plantoes: Path,
                                 entregas_antes: dict[str, dict[str, str]], tmp_path: Path) -> None:
    entrega = pasta_dos_plantoes / plantao / "outputs"
    rodar_plantao(plantao)
    assert _sha256_por_arquivo(entrega) == entregas_antes[plantao]

    # numa cópia: se a trava falhar, quem ganha arquivo é a cópia, e não a entrega real
    copia = shutil.copytree(entrega, tmp_path / "outputs")
    recusada = gerar_documentos(tmp_path, copia)
    assert recusada.codigo == 2
    assert "a entrega real é só lida" in recusada.erros[0]
    assert _sha256_por_arquivo(copia) == entregas_antes[plantao]


def test_versao_continua_a_da_pasta(
        banco_novo: Path, pasta_dos_plantoes: Path, entregas_antes: dict[str, dict[str, str]]) -> None:
    saida = shutil.copytree(pasta_dos_plantoes / P15 / "outputs", banco_novo.parent / "saida")
    rodada = gerar_documentos(pasta_dos_plantoes / P15, saida)
    assert [arquivo.name for arquivo in rodada.arquivos] == [
        "15-12-26-uti2-evolucoes-noturno-v5.docx", "15-12-26-uti2-ficha-cola-noturno-v2.docx",
        "15-12-26-uti2-ficha-cola-noturno-v2.pdf", "15-12-26-uti2-exames-internacao-v4.xlsx"]
    assert entregas_antes[P15].items() <= _sha256_por_arquivo(saida).items()


def test_recarregar_o_plantao_substitui_a_leitura(banco_novo: Path, pasta_dos_plantoes: Path) -> None:
    leito, saida = "09", banco_novo.parent / "saida"
    copia = shutil.copytree(pasta_dos_plantoes / P15, banco_novo.parent / "plantao",
                            ignore=shutil.ignore_patterns("outputs"))
    assert gerar_documentos(copia, saida).codigo == 0
    completa = _linhas_por_tabela_e_leito(banco_novo)

    # só o leito 09 tem linha extra no balanço: sem ela o arquivo fica vazio, e a linha velha tem de sumir do texto
    _tirar_da_leitura(copia, leito, "linhas_extras_do_balanco*.json")
    _carregar_e_calcular(copia, saida)
    assert _linhas_por_tabela_e_leito(banco_novo) == completa - Counter(
        [("documento_evolucao_linhas", leito), ("documento_textos_finais", leito)])

    _tirar_da_leitura(copia, leito, "*.json")
    rodada = gerar_documentos(copia, saida)
    assert rodada.codigo == 0, rodada.erros
    assert _linhas_por_tabela_e_leito(banco_novo) == {
        onde: quantas for onde, quantas in completa.items() if onde[1] != leito}
    for arquivo in rodada.arquivos:
        assert leito not in {do_texto for do_texto, _ in texto_por_leito_e_secao(arquivo)}


def test_historico_de_exames_junta_os_plantoes(banco_novo: Path, pasta_dos_plantoes: Path) -> None:
    entregue = texto_por_leito_e_secao(pasta_dos_plantoes / P20 / "outputs" / EXAMES_DE_20_12)
    da_entrega = {leito: len(titulos) - 2  # as duas primeiras colunas são Exame e Unid.
                  for (leito, secao), titulos in entregue.items() if secao == "COLETAS"}
    for plantao in PLANTOES:
        chave_plantao = _carregar_e_calcular(
            pasta_dos_plantoes / plantao, banco_novo.parent / "saida", "+preparado_exames")
    # não duplica coleta, nem mistura quem ocupou o mesmo leito antes
    assert _coletas_por_leito(banco_novo, chave_plantao) == da_entrega

    # o leito 04 não teve coleta nova em 20/12: sem os exames dele na leitura, o histórico vem dos outros plantões
    copia = shutil.copytree(pasta_dos_plantoes / P20, banco_novo.parent / "plantao",
                            ignore=shutil.ignore_patterns("outputs"))
    _tirar_da_leitura(copia, "04", "exames_de_laboratorio*.json")
    _carregar_e_calcular(copia, banco_novo.parent / "saida", "+preparado_exames")
    assert _coletas_por_leito(banco_novo, chave_plantao) == da_entrega


def _conferir_com_a_entrega(documento: str, pasta_do_plantao: Path, entregue: str, gerados: list[Path]) -> None:
    """Passa só se toda diferença está em `diferencas_aceitas.json`; o relatório sai nos dois casos."""
    gerado = next(arquivo for arquivo in gerados if arquivo.name == re.sub(r"-v\d+(?=\.)", "", entregue))
    aceitas = ler_diferencas(pasta_do_plantao / "leitura" / "diferencas_aceitas.json")
    todas = diferencas(pasta_do_plantao / "outputs" / entregue, gerado)
    sobram = diferencas(pasta_do_plantao / "outputs" / entregue, gerado, aceitas)
    chave_plantao = ler_pasta(pasta_do_plantao).chave_plantao
    relatorio = _gravar_relatorio(documento, chave_plantao, entregue, todas, sobram, aceitas)
    sem_aceite = len(sobram)  # só o número: o texto das diferenças é de paciente e fica no relatório
    assert sem_aceite == 0, f"ver {relatorio}"


def _gravar_relatorio(documento: str, chave_plantao: str, entregue: str, todas: list[Diferenca],
                      sobram: list[Diferenca], aceitas: list[Diferenca]) -> Path:
    encontradas = {diferenca.chave for diferenca in todas}
    em_uso = sorted((aceita for aceita in aceitas if aceita.chave in encontradas), key=lambda aceita: aceita.motivo)
    linhas = [
        f"# {documento}, {chave_plantao}: gerado × {entregue}", "", O_QUE_PROVA[documento], "",
        f"Diferenças: {len(todas)}. Aceitas: {len(todas) - len(sobram)}. Sem aceite: {len(sobram)}.",
        "", "## Sem aceite", "", *map(_descrever, sobram), "", "## Aceitas", "", *map(_descrever, em_uso)]
    saidas = Path(os.environ.get("PASTA_DAS_SAIDAS") or PASTA_DOS_DADOS / "saidas-de-teste")
    pasta = saidas / chave_plantao / "conferencia"
    pasta.mkdir(parents=True, exist_ok=True)
    relatorio = pasta / f"diferencas-{documento}.md"
    relatorio.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return relatorio


def _descrever(diferenca: Diferenca) -> str:
    motivo = f"\n  - {diferenca.motivo}: {diferenca.fonte}" if diferenca.motivo else ""
    return (f"- leito {diferenca.leito}, {diferenca.secao}\n  - entregue: {diferenca.na_entrega!r}\n"
            f"  - gerado: {diferenca.no_gerado!r}{motivo}")


def _sha256_por_arquivo(pasta: Path) -> dict[str, str]:
    impressoes = {}
    for arquivo in (arquivo for arquivo in pasta.rglob("*") if arquivo.is_file()):
        with arquivo.open("rb") as aberto:
            impressoes[str(arquivo.relative_to(pasta))] = file_digest(aberto, "sha256").hexdigest()
    return impressoes


def _tirar_da_leitura(copia_do_plantao: Path, leito: str, arquivos: str) -> None:
    for arquivo in (copia_do_plantao / "leitura").glob(arquivos):
        linhas = json.loads(arquivo.read_bytes())
        arquivo.write_text(json.dumps([linha for linha in linhas if linha.get("leito") != leito]), encoding="utf-8")


def _carregar_e_calcular(pasta_do_plantao: Path, pasta_de_saida: Path, selecao: str | None = None) -> str:
    leitura = ler_pasta(pasta_do_plantao)
    carregar(abrir_pipeline(), leitura, pasta_do_plantao, pasta_de_saida)
    regras = calcular(leitura.chave_plantao, selecao)
    assert regras.ok, regras.erros
    return leitura.chave_plantao


def _coletas_por_leito(caminho_do_banco: Path, chave_plantao: str) -> dict[str, int]:
    """Duas amostras na mesma hora são duas coletas, como nas colunas da planilha."""
    with duckdb.connect(caminho_do_banco) as banco:
        assert banco.sql("""
            select 1 from preparado.preparado_exames
            group by chave_paciente, coletado_em, analito, amostra having count(*) > 1""").fetchall() == []
        return dict(banco.sql("""
            select pacientes.leito, count(distinct (exames.coletado_em, exames.amostra))
            from preparado.preparado_todos_os_pacientes as pacientes
            inner join preparado.preparado_exames as exames using (chave_paciente)
            where pacientes.chave_plantao = $chave_plantao
            group by pacientes.leito""", params={"chave_plantao": chave_plantao}).fetchall())


def _linhas_por_tabela_e_leito(caminho_do_banco: Path) -> Counter[tuple[str, str]]:
    """Das tabelas de `documentos` com leito; as da planilha têm o leito no nome da aba ("L09 …")."""
    with duckdb.connect(caminho_do_banco) as banco:
        tabelas = banco.sql("""
            select table_name, min(column_name) from duckdb_columns()
            where schema_name = 'documentos' and column_name in ('aba', 'leito') group by table_name""").fetchall()
        return Counter({(tabela, leito): quantas for tabela, coluna in tabelas for leito, quantas in banco.sql(rf"""
            select regexp_extract({coluna}, '^L?(\d\d)', 1) as do_leito, count(*) from documentos.{tabela}
            where do_leito <> '' group by do_leito""").fetchall()})
