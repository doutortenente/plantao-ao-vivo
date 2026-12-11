"""Os nós do Kedro: cada um chama a função da etapa e conta no log o que ela fez.

O que é só do Kedro mora aqui: onde ficam as pastas dentro da pasta do plantão e como uma etapa que parou
(`etapas.Parou`) vira o código de saída do `kedro run`.
"""
import functools
import logging
from pathlib import Path

import click

from plantao_ao_vivo import etapas
from plantao_ao_vivo.gerador import conferir as conferencia
from plantao_ao_vivo.preparo import preparar as preparo

log = logging.getLogger(__name__)

# dentro da pasta do plantão (--params=pasta=...); o plantao.json e a prévia estão no conf/base/catalog.yml
ENTRADA, PREPARO, SAIDA = "entrada", "preparo", "saida"


class Falha(click.ClickException):
    """Etapa que parou: o `kedro run` termina com o código dela e a mensagem dela, sem a pilha de erro."""

    def __init__(self, parou):
        super().__init__(str(parou))
        self.exit_code = parou.codigo

    def show(self, file=None):
        click.echo(self.message, err=True)


def _etapa(func):
    @functools.wraps(func)
    def com_codigo_de_saida(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except etapas.Parou as parou:
            raise Falha(parou) from None
    return com_codigo_de_saida


@_etapa
def preparar(pasta, entrada):
    """Arruma o material de <pasta>/entrada (ou da pasta dita em --params=entrada=...) em <pasta>/preparo."""
    origem = Path(entrada) if entrada else Path(pasta) / ENTRADA
    if not origem.is_dir():
        raise etapas.Parou(f"ERRO: não achei a pasta de entrada {origem}. Ponha o material do plantão nela, ou diga "
                           "onde ele está com --params=entrada=<pasta>.", 2)
    destino = Path(pasta) / PREPARO
    manifest = preparo.preparar(origem, destino)
    for arq in manifest["arquivos"]:
        log.info(f"{arq['arquivo']}: {arq['tipo']}" + (f", {arq['paginas']} pág." if "paginas" in arq else "")
                 + (f", leitos {', '.join(arq['leitos'])}" if arq.get("leitos") else ""))
    for aviso in manifest["avisos"]:
        log.info("aviso: " + aviso)
    log.info(f"manifest: {destino / 'manifest.json'}")


@_etapa
def validar(plantao):
    pronto, avisos = etapas.validar(plantao)
    for aviso in avisos:
        log.info("aviso: " + aviso)
    log.info("Validação: OK")
    return pronto, avisos


def calcular(plantao):
    """Só a conta. Os avisos vão para o arquivo da prévia; no log, quantos são."""
    texto, avisos = etapas.calcular(plantao)
    log.info(f"Prévia: {len(avisos)} aviso(s) no rodapé")
    return texto, avisos


@_etapa
def gerar(pronto, pasta, sem_ajuste):
    gerado = etapas.gerar(pronto, Path(pasta) / SAIDA, sem_ajuste)
    if not gerado["pdf"]:
        log.warning("AVISO: sem LibreOffice, o PDF da ficha-cola não foi gerado.")
    log.info(gerado["evolucoes"])
    log.info(gerado["ficha"])
    return gerado


def calcular_para_entregar(plantao, avisos_validacao):
    """O texto e os avisos do plantão inteiro (os da validação e os da conta), como vão para a entrega."""
    texto, avisos_motor = etapas.calcular(plantao)
    avisos = etapas.juntar_avisos(avisos_validacao, avisos_motor)
    if avisos:
        log.info("\nRodapé (conferir — fora do bloco):")
        for aviso in avisos:
            log.info("- " + aviso)
    return texto, avisos


def conferir(pronto, gerado, sem_ajuste):
    conferido = etapas.conferir(pronto, gerado, sem_ajuste)
    log.info(conferencia.relatorio(conferido["erros"], conferido["avisos"], conferido["pngs"]))
    return conferido


@_etapa
def entregar(pronto, texto, avisos, gerado, conferido):
    entregue = etapas.entregar(pronto, texto, avisos, gerado, conferido)
    for linha in entregue["mudou"]:
        log.info(linha)
    log.info(f"Rascunho do chat: {entregue['mensagem']}")
    etapas.liberar(gerado, conferido)
