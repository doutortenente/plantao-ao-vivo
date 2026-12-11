"""Os nós do Kedro: cada um chama a função da etapa e conta no log o que ela fez.

O que é só do Kedro mora aqui: onde ficam as pastas dentro da pasta do plantão e como uma etapa que parou
(`etapas.Parou`) vira o código de saída do `kedro run`.
"""
import functools
import json
import logging
from pathlib import Path

import click

from plantao_ao_vivo import banco, etapas
from plantao_ao_vivo.banco import carga, consulta
from plantao_ao_vivo.entrega import sasi as arquivos_do_sasi
from plantao_ao_vivo.exames import site as exames_do_site
from plantao_ao_vivo.gerador import conferir as conferencia
from plantao_ao_vivo.preparo import preparar as preparo

log = logging.getLogger(__name__)

# dentro da pasta do plantão (--params=pasta=...); o plantao.json e a prévia estão no conf/base/catalog.yml
ENTRADA, PREPARO, SAIDA = "entrada", "preparo", "saida"
EVOLUCAO_ANTERIOR, EVOLUCAO_DO_BANCO = "evolucao_anterior.json", "evolucao-do-banco.txt"  # dentro do preparo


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
    return manifest


def evolucao_do_banco(manifest, pasta, arquivo_do_banco, unidade):
    """Leito sem arquivo de evolução no material ganha a do último plantão guardado no banco.

    O arquivo que ele manda vale sempre: o banco só entra onde não veio arquivo, e cada leito que veio do banco
    diz de qual plantão veio (`origem`) e de quem era (`nome`). O texto inteiro fica em preparo/evolucao-do-banco.txt.
    Banco que não existe, vazio ou que não abre não para o preparo: vira uma linha no log."""
    destino, arquivo = Path(pasta) / PREPARO, banco.caminho(arquivo_do_banco)
    try:
        ultimo = consulta.anterior(arquivo, unidade, fora_da_pasta=banco.rotulo(pasta))
        lidos, textos = consulta.evolucao_anterior(arquivo, ultimo) if ultimo else ({}, {})
    except banco.Erro as erro:
        log.info(f"aviso: banco: {erro}")
        return
    if not ultimo:
        log.info(f"Banco: nenhum plantão guardado antes deste ({arquivo})")
        return
    de_onde = consulta.descricao(ultimo)
    do_arquivo = {n for n, tem in manifest["leitos"].items() if tem["evolucao"]}
    do_banco = {n: dados for n, dados in lidos.items() if n not in do_arquivo}
    if not do_banco:
        log.info(f"Banco: último plantão guardado: {de_onde}. Todo leito dele veio com arquivo de evolução")
        return
    js = destino / EVOLUCAO_ANTERIOR
    atuais = json.loads(js.read_text(encoding="utf-8")) if js.exists() else {}
    evolucoes = {n: dados for n, dados in atuais.items() if n in do_arquivo} | do_banco
    js.write_text(json.dumps(dict(sorted(evolucoes.items())), ensure_ascii=False, indent=2), encoding="utf-8")
    (destino / EVOLUCAO_DO_BANCO).write_text("\n\n".join(textos[n] for n in sorted(do_banco)) + "\n",
                                             encoding="utf-8")
    aviso = (f"evolução anterior de {len(do_banco)} leito(s) veio do banco ({de_onde}), porque não veio arquivo: "
             + "; ".join(f"L{n} {dados['nome']}" for n, dados in sorted(do_banco.items()))
             + ". É o texto que o motor escreveu, sem o que foi alterado à mão no Word: conferir se o paciente de "
             "cada leito é o mesmo")
    manifest["evolucao_do_banco"] = {"plantao": de_onde, "leitos": sorted(do_banco)}
    manifest["avisos"].append(aviso)
    (destino / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("aviso: " + aviso)
    log.info(f"Banco: texto inteiro em {destino / EVOLUCAO_DO_BANCO}")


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


def texto_para_guardar(plantao, avisos_validacao):
    """O texto das evoluções do plantão que já passou na validação (os avisos dela só põem este nó depois)."""
    return etapas.calcular(plantao)[0]


@_etapa
def guardar(plantao, texto, pasta, arquivo_do_banco):
    """Guarda o plantão no banco: o JSON de cada leito, o texto da evolução e os exames que estão na pasta."""
    arquivo = banco.caminho(arquivo_do_banco)
    try:
        coletas, avisos = carga.exames_da_pasta(pasta, plantao)
        guardado = carga.guardar(arquivo, plantao, texto, coletas, banco.rotulo(pasta))
    except banco.Erro as erro:
        raise etapas.Parou(f"ERRO: {erro}.", 2) from None
    for aviso in avisos:
        log.info("aviso: " + aviso)
    log.info(f"Banco: {guardado['unidade']}, {guardado['data']:%d/%m/%Y} {guardado['turno']} guardado em {arquivo}: "
             f"{guardado['leitos']} leito(s), {guardado['valores']} valor(es) de exame em {guardado['coletas']} "
             "coleta(s)")


@_etapa
def sasi(pronto, pasta):
    """Escreve em <pasta>/sasi os números do plantão com os nomes de campo do SASI. Não grava no Supabase."""
    try:
        escrito = arquivos_do_sasi.escrever(pronto, pasta)
    except arquivos_do_sasi.Erro as erro:
        raise etapas.Parou(f"ERRO: {erro}.", 2) from None
    for numero, _, avisos in escrito["leitos"]:
        for aviso in avisos:
            log.info(f"aviso: L{numero}: {aviso}")
    log.info(f"SASI: {len(escrito['leitos'])} leito(s) e {escrito['linhas']} linha(s) de sinais vitais em "
             f"{escrito['pasta']}. Nada foi gravado no Supabase: a gravação é do deploy.")


@_etapa
def exames(pasta):
    """Busca os exames dos leitos no Banco de Resultados e grava em <pasta> as linhas do Laboratório e a série de 72 h."""
    try:
        feito = exames_do_site.puxar(pasta, ao_progresso=log.info)
    except exames_do_site.Erro as erro:
        raise etapas.Parou(f"ERRO: {str(erro).rstrip('.')}.", erro.codigo) from None
    for aviso in feito["avisos"]:
        log.info("aviso: " + aviso)
    if feito["sem_coleta"]:
        log.info("sem coleta nas últimas horas: leito(s) " + ", ".join(feito["sem_coleta"]))
    log.info(f"Exames: {len(feito['leitos'])} leito(s) do {feito['origem']}, {feito['laudos']} laudo(s) no site e "
             f"{feito['baixados']} baixado(s) agora, em {Path(pasta) / exames_do_site.SITE} (para ler: "
             f"{exames_do_site.PAINEL}); série de 72 h da ficha em {exames_do_site.SERIE}.")
