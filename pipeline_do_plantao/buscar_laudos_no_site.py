"""Busca no Banco de Resultados os laudos dos pacientes do plantão e grava os PDF em `inputs/laudos/`.

A lista do site e os PDF entram no banco como vieram. Qual laudo é do paciente, qual falta ler e o que há de PDF em cada
resposta é o dbt que diz: `regras_laudos_ainda_nao_lidos` escolhe o que baixar, `documento_laudos_para_ler` o que gravar.
"""
import json
from datetime import datetime
from itertools import count
from pathlib import Path
from zoneinfo import ZoneInfo

import dlt
from dlt.common.configuration import configspec, resolve_configuration
from dlt.common.configuration.exceptions import ConfigFieldMissingException
from dlt.common.configuration.specs import BaseConfiguration
from dlt.common.typing import TSecretStrValue
from dlt.extract import DltResource, DltSource
from dlt.pipeline.exceptions import PipelineStepFailed
from dlt.sources.helpers.requests import Client
from dlt.sources.helpers.rest_client import RESTClient
from dlt.sources.helpers.rest_client.paginators import PageNumberPaginator
from dlt.sources.rest_api import rest_api_source
from requests import RequestException, Response, Session

from pipeline_do_plantao.calcular_regras_com_dbt import calcular
from pipeline_do_plantao.escolher_banco import abrir_pipeline
from pipeline_do_plantao.ler_tabelas_finais import ler

SECAO_DA_CONFIGURACAO = ("sources", "banco_de_resultados")
CABECALHOS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
    "X-Requested-With": "XMLHttpRequest",
}
COLUNAS_DO_LAUDO = ("id_doc", "nm_doc_titulo", "dt_doc_real", "dt_doc_incl", "ds_doc_exames")


class FaltaCredencialDoSite(RuntimeError):
    def __init__(self) -> None:
        super().__init__("falta a credencial do Banco de Resultados; siga skills/ler-exames-do-laboratorio")


class FaltaCampoDoLogin(RuntimeError):
    def __init__(self, campos: list[str]) -> None:
        super().__init__(f"falta {' e '.join(campos)} em [sources.banco_de_resultados] de .dlt/secrets.toml: o nome do "
                         "campo no formulário de login, como está na credencial \"Banco de Resultados\" do n8n")


class LoginRecusadoPeloSite(RuntimeError):
    def __init__(self, status: int) -> None:
        super().__init__(f"o Banco de Resultados recusou o login (status {status}); confira usuário e senha")


class RegraReprovouABusca(RuntimeError):
    pass


class SiteNaoRespondeu(RuntimeError):
    def __init__(self) -> None:
        super().__init__("o Banco de Resultados não respondeu à busca (site fora do ar ou sessão encerrada); busque de novo")


@configspec
class CredencialDoSite(BaseConfiguration):
    """Endereço e credencial, lidos pelo dlt de `[sources.banco_de_resultados]` ou do ambiente."""

    endereco: str = None
    usuario: TSecretStrValue = None
    senha: TSecretStrValue = None
    campo_do_usuario: str = None
    campo_da_senha: str = None


def _texto(*colunas: str) -> dict:
    return {coluna: {"data_type": "text"} for coluna in colunas}


def buscar(chave_plantao: str, pacientes: list[dict], pasta: Path) -> list[Path]:
    """Devolve os PDF que falta ler, em `pasta/inputs/laudos/`; `laudos.json`, ao lado, diz a inclusão e a pendência.

    `pacientes` são as linhas de `regras_pacientes_a_pesquisar_no_site`; a leitura do plantão já tem de estar no banco.
    """
    credencial = _ler_credencial()
    pipeline = abrir_pipeline("site_de_exames")
    sessao = _entrar(credencial)
    _baixar(pipeline, lista_de_laudos(credencial.endereco, sessao, pacientes))
    _calcular(chave_plantao, "+regras_laudos_ainda_nao_lidos")
    if a_baixar := {laudo["id_doc"] for laudo in ler(pipeline, "regras_laudos_ainda_nao_lidos", "regras")}:
        _baixar(pipeline, pdfs_dos_laudos(credencial.endereco, sessao, sorted(a_baixar)))
    _calcular(chave_plantao, "preparado_pdfs_dos_laudos documento_laudos_para_ler")
    return _gravar(ler(pipeline, "documento_laudos_para_ler"), pasta / "inputs" / "laudos")


def lista_de_laudos(endereco: str, sessao: Session, pesquisados: list[dict]) -> DltSource:
    """`pacientes_pesquisados` e `laudos`: tudo o que a pesquisa por nome devolve, inclusive homônimo e laudo antigo."""
    agora = datetime.now(ZoneInfo("America/Sao_Paulo"))
    pacientes = dlt.resource(
        [[paciente | {"pesquisado_em": agora.isoformat(sep=" ", timespec="seconds")}
          for paciente in pesquisados]],  # uma página: a lista de dentro
        name="pacientes_pesquisados", write_disposition="merge", merge_key="chave_plantao",
        columns=_texto("chave_plantao", "leito", "nome", "internado_em", "pesquisado_em"))
    return rest_api_source({
        "client": {"base_url": endereco, "headers": CABECALHOS, "session": sessao},
        "resources": [pacientes, {
            "name": "laudos",
            "endpoint": {
                "path": "/Lista/PesquisarResultados/",
                "method": "POST",
                "json": {"tipo": "di", "titulo": "{resources.pacientes_pesquisados.nome}",
                         "data_ini": "{resources.pacientes_pesquisados.internado_em}",
                         "data_fim": agora.date().isoformat(), "pasta": 1, "pagina": 1},
                "data_selector": "lista_docs",
                # o dlt para ao chegar em maximum_page, sem pedir essa página: 31 dá as 30 do fluxo antigo
                "paginator": PageNumberPaginator(
                    base_page=1, page_body_path="pagina", total_path="total_pages", maximum_page=31),
                "response_actions": [{"status_code": 200, "action": _completar_pagina}],
            },
            "include_from_parent": ["nome"],
            "processing_steps": [{"map": lambda laudo: {
                "nome_pesquisado": laudo["_pacientes_pesquisados_nome"]} | {
                coluna: laudo.get(coluna) for coluna in COLUNAS_DO_LAUDO}}],
            "write_disposition": "merge",
            "primary_key": "id_doc",
            "merge_key": "nome_pesquisado",  # a pesquisa nova troca a anterior do mesmo nome, com o que saiu do site
            "columns": _texto("nome_pesquisado", *COLUNAS_DO_LAUDO),
        }],
    }, name="banco_de_resultados", max_table_nesting=0)


@dlt.resource(name="pdfs_dos_laudos", write_disposition="merge", primary_key="id_doc",
              columns=_texto("id_doc", "resposta_do_site"))
def pdfs_dos_laudos(endereco: str, sessao: Session, ids_dos_laudos: list[str]):
    """A resposta do site como veio, mesmo quando não é PDF: é dela que sai o aviso `site_sem_pdf`."""
    site = RESTClient(base_url=endereco, headers=CABECALHOS, session=sessao)
    for id_doc in ids_dos_laudos:
        resposta = site.post("/Lista/GetBase64/", json={"id_doc": int(id_doc) if id_doc.isdecimal() else id_doc})
        yield {"id_doc": id_doc, "resposta_do_site": resposta.text}


def _ler_credencial() -> CredencialDoSite:
    try:
        return resolve_configuration(CredencialDoSite(), sections=SECAO_DA_CONFIGURACAO)
    except ConfigFieldMissingException as falta:
        if {"usuario", "senha"} & set(falta.fields):
            raise FaltaCredencialDoSite from falta
        raise FaltaCampoDoLogin(falta.fields) from falta


def _entrar(credencial: CredencialDoSite) -> Session:
    """A sessão que leva o cookie do login nas chamadas seguintes."""
    # uma tentativa só: repetir login recusado pode bloquear a conta
    try:
        resposta = Client(raise_for_status=False, request_max_attempts=1).post(
            f"{credencial.endereco}/Autenticacao/Auth", headers={"User-Agent": CABECALHOS["User-Agent"]},
            data={credencial.campo_do_usuario: credencial.usuario, credencial.campo_da_senha: credencial.senha},
            allow_redirects=False)
    except RequestException as falha:
        raise SiteNaoRespondeu from falha
    if not resposta.cookies or not resposta.headers.get("Location"):
        raise LoginRecusadoPeloSite(resposta.status_code)
    return Client(raise_for_status=False, session_attrs={"cookies": resposta.cookies}).session


def _baixar(pipeline: dlt.Pipeline, fonte: DltSource | DltResource) -> None:
    try:
        pipeline.run(fonte)
    except PipelineStepFailed as falha:
        if falha.step == "extract":
            raise SiteNaoRespondeu from falha
        raise


def _calcular(chave_plantao: str, modelos: str) -> None:
    # cautious: a busca vem antes da leitura pronta, e o dbt rodaria os testes de leitura que tocam estas tabelas
    calculo = calcular(chave_plantao, f"{modelos} --indirect-selection cautious")
    if not calculo.ok:
        raise RegraReprovouABusca("\n".join(calculo.erros) or str(calculo.excecao))


def _completar_pagina(resposta: Response) -> None:
    """O fluxo antigo aceitava a página dentro de um texto JSON e sem `total_pages`, que aí vale 1."""
    pagina = resposta.json()
    if isinstance(pagina, str):
        pagina = json.loads(pagina)
    resposta._content = json.dumps(pagina | {"total_pages": pagina.get("total_pages") or 1}).encode()


def _gravar(laudos: list[dict], destino: Path) -> list[Path]:
    destino.mkdir(parents=True, exist_ok=True)
    pdfs = [_gravar_sem_sobrescrever(destino / f"{laudo['id_doc']}.pdf", laudo.pop("pdf")) for laudo in laudos]
    (destino / "laudos.json").write_text(json.dumps(laudos, ensure_ascii=False, indent=2), "utf-8")
    return pdfs


def _gravar_sem_sobrescrever(arquivo: Path, conteudo: bytes) -> Path:
    """Laudo reemitido muda de conteúdo com o mesmo id: o PDF novo fica com o nome; o antigo vira `<id>-anterior-N`."""
    if arquivo.exists() and arquivo.read_bytes() != conteudo:
        arquivo.rename(next(livre for numero in count(1) if not (
            livre := arquivo.with_name(f"{arquivo.stem}-anterior-{numero}.pdf")).exists()))
    if not arquivo.exists():
        arquivo.write_bytes(conteudo)
    return arquivo
