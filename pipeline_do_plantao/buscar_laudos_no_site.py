"""Busca no Banco de Resultados os laudos dos pacientes do plantão e grava os PDF em `inputs/laudos/`.

A lista do site entra no banco sem filtro. Qual laudo é do paciente e qual falta ler é o dbt que diz, em
`regras_laudos_ainda_nao_lidos`; só esses têm o PDF baixado.
"""
import base64
import json
from datetime import date, datetime
from itertools import count
from pathlib import Path
from typing import Annotated, ClassVar
from zoneinfo import ZoneInfo

import dlt
from dlt.common.configuration import configspec, resolve_configuration
from dlt.common.configuration.exceptions import ConfigFieldMissingException
from dlt.common.configuration.specs.base_configuration import NotResolved
from dlt.common.typing import TSecretStrValue
from dlt.extract import DltSource
from dlt.sources.helpers.requests import Client
from dlt.sources.helpers.rest_client import RESTClient
from dlt.sources.helpers.rest_client.auth import AuthConfigBase
from dlt.sources.helpers.rest_client.paginators import PageNumberPaginator
from dlt.sources.rest_api import rest_api_source
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from requests import PreparedRequest, Response

from pipeline_do_plantao.calcular_regras_com_dbt import calcular
from pipeline_do_plantao.carregar_leitura_no_banco import criar_tabelas
from pipeline_do_plantao.escolher_banco import abrir_pipeline

SECAO_DA_CONFIGURACAO = ("sources", "banco_de_resultados")
CABECALHOS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
    "X-Requested-With": "XMLHttpRequest",
}
COMECO_DE_PDF_EM_BASE64 = "JVBERi0"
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


class SiteNaoDevolveuALista(RuntimeError):
    def __init__(self) -> None:
        super().__init__("o Banco de Resultados não devolveu a lista de laudos (sessão encerrada?); busque de novo")


class PacientePesquisado(BaseModel):
    """O pedido de busca: sem nome completo ou sem data de internação não há como separar os laudos do paciente."""

    leito: str
    nome: Annotated[str, Field(pattern=r"\S\s+\S")]
    internado_em: date


PEDIDO = TypeAdapter(list[PacientePesquisado], config=ConfigDict(hide_input_in_errors=True))


@configspec
class SessaoDoSite(AuthConfigBase):
    """Endereço e credencial, lidos pelo dlt de `[sources.banco_de_resultados]` ou do ambiente, e o cookie do login."""

    __section__: ClassVar[str] = None  # sem isto o dlt procura em [sources.banco_de_resultados.credentials]

    endereco: str = None
    usuario: TSecretStrValue = None
    senha: TSecretStrValue = None
    campo_do_usuario: str = None
    campo_da_senha: str = None
    cookie: Annotated[TSecretStrValue | None, NotResolved()] = None

    def entrar(self) -> None:
        # uma tentativa só: repetir login recusado pode bloquear a conta
        resposta = Client(raise_for_status=False, request_max_attempts=1).post(
            f"{self.endereco}/Autenticacao/Auth", headers={"User-Agent": CABECALHOS["User-Agent"]},
            data={self.campo_do_usuario: self.usuario, self.campo_da_senha: self.senha}, allow_redirects=False)
        if not resposta.cookies or not resposta.headers.get("Location"):
            raise LoginRecusadoPeloSite(resposta.status_code)
        self.cookie = "; ".join(f"{nome}={valor}" for nome, valor in resposta.cookies.items())

    def __call__(self, request: PreparedRequest) -> PreparedRequest:
        request.headers["Cookie"] = self.cookie
        return request


def _texto(*colunas: str) -> dict:
    return {coluna: {"data_type": "text"} for coluna in colunas}


def buscar(chave_plantao: str, pacientes: list[dict], pasta: Path) -> list[Path]:
    """Devolve os PDF que falta ler, em `pasta/inputs/laudos/`; `laudos.json`, ao lado, diz a inclusão e a pendência.

    De cada paciente usa `leito`, `nome` e `internado_em`. O nome vai para o site como chega; quem chama o manda sem
    acento e em maiúsculas (macro `nome_comparado`), que é como o fluxo antigo pesquisava.
    """
    pipeline = abrir_pipeline("site_de_exames")
    sessao = _ler_credencial()
    pesquisados = PEDIDO.validate_python(pacientes)
    criar_tabelas(abrir_pipeline())
    sessao.entrar()
    pipeline.run(lista_de_laudos(sessao, chave_plantao, pesquisados))
    # cautious: a busca vem antes da leitura pronta, e o dbt rodaria os testes de leitura que tocam estas tabelas
    calculo = calcular(chave_plantao, "+regras_laudos_ainda_nao_lidos --indirect-selection cautious")
    if not calculo.ok:
        raise RuntimeError("\n".join(calculo.erros) or str(calculo.excecao))
    a_baixar = [id_doc for (id_doc,) in _consultar(
        pipeline, "select id_doc from regras.regras_laudos_ainda_nao_lidos order by coletado_em")]
    if not a_baixar:
        return []
    pipeline.run(pdfs_dos_laudos(sessao, a_baixar))
    return _gravar_pdfs(pasta / "inputs" / "laudos", _consultar(pipeline, """
        select id_doc, cast(incluido_em as varchar), pendente, resposta_do_site
        from regras.regras_laudos_ainda_nao_lidos
        inner join site_de_exames.pdfs_dos_laudos using (id_doc)
        order by coletado_em"""))


def lista_de_laudos(sessao: SessaoDoSite, chave_plantao: str, pesquisados: list[PacientePesquisado]) -> DltSource:
    """`pacientes_pesquisados` e `laudos`: tudo o que a pesquisa por nome devolve, inclusive homônimo e laudo antigo."""
    agora = datetime.now(ZoneInfo("America/Sao_Paulo"))
    pacientes = dlt.resource(
        [[{"chave_plantao": chave_plantao, "pesquisado_em": agora.isoformat(sep=" ", timespec="seconds")}
          | paciente.model_dump(mode="json") for paciente in pesquisados]],  # uma página: a lista de dentro
        name="pacientes_pesquisados", write_disposition="merge", merge_key="chave_plantao",
        columns=_texto("chave_plantao", "leito", "nome", "internado_em", "pesquisado_em"))
    return rest_api_source({
        "client": {"base_url": sessao.endereco, "headers": CABECALHOS, "auth": sessao},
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
def pdfs_dos_laudos(sessao: SessaoDoSite, ids_dos_laudos: list[str]):
    """A resposta do site como veio, mesmo quando não é PDF: é dela que sai o aviso `site_sem_pdf`."""
    site = RESTClient(base_url=sessao.endereco, headers=CABECALHOS, auth=sessao)
    for id_doc in ids_dos_laudos:
        resposta = site.post("/Lista/GetBase64/", json={"id_doc": int(id_doc) if id_doc.isdecimal() else id_doc})
        yield {"id_doc": id_doc, "resposta_do_site": resposta.text}


def _ler_credencial() -> SessaoDoSite:
    try:
        return resolve_configuration(SessaoDoSite(), sections=SECAO_DA_CONFIGURACAO)
    except ConfigFieldMissingException as falta:
        if {"usuario", "senha"} & set(falta.fields):
            raise FaltaCredencialDoSite from falta
        raise FaltaCampoDoLogin(falta.fields) from falta


def _completar_pagina(resposta: Response) -> None:
    """O fluxo antigo aceitava a página dentro de um texto JSON e sem `total_pages`, que aí vale 1."""
    try:
        pagina = resposta.json()
    except ValueError as erro:
        raise SiteNaoDevolveuALista from erro
    if isinstance(pagina, str):
        pagina = json.loads(pagina)
    resposta._content = json.dumps(pagina | {"total_pages": pagina.get("total_pages") or 1}).encode()


def _gravar_pdfs(destino: Path, laudos: list[tuple]) -> list[Path]:
    destino.mkdir(parents=True, exist_ok=True)
    indice = destino / "laudos.json"
    gravados = {laudo["id_doc"]: laudo for laudo in json.loads(indice.read_text("utf-8"))} if indice.exists() else {}
    arquivos = []
    for id_doc, incluido_em, pendente, resposta in laudos:
        pdf = resposta.strip()
        if pdf.startswith('"'):
            pdf = json.loads(pdf)
        if pdf.startswith(COMECO_DE_PDF_EM_BASE64):
            arquivos.append(_gravar_sem_sobrescrever(destino / f"{id_doc}.pdf", base64.b64decode(pdf)))
            gravados[id_doc] = {"id_doc": id_doc, "incluido_em": incluido_em, "pendente": pendente}
    indice.write_text(json.dumps(list(gravados.values()), ensure_ascii=False, indent=2), "utf-8")
    return arquivos


def _gravar_sem_sobrescrever(arquivo: Path, conteudo: bytes) -> Path:
    """Laudo reemitido muda de conteúdo com o mesmo id: o PDF novo fica com o nome; o antigo vira `<id>-anterior-N`."""
    if arquivo.exists() and arquivo.read_bytes() != conteudo:
        arquivo.rename(next(livre for numero in count(1) if not (
            livre := arquivo.with_name(f"{arquivo.stem}-anterior-{numero}.pdf")).exists()))
    if not arquivo.exists():
        arquivo.write_bytes(conteudo)
    return arquivo


def _consultar(pipeline: dlt.Pipeline, consulta: str) -> list[tuple]:
    with pipeline.sql_client() as banco, banco.execute_query(consulta) as linhas:
        return linhas.fetchall()
