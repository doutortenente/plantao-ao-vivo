# -*- coding: utf-8 -*-
"""
entrega.py — a rodada inteira do plantão (o comando é o gerar_docx.py) e o rascunho do chat.

  entregar_plantao()  prepara, valida, gera, ajusta, confere e escreve o rascunho; devolve a Rodada, sem imprimir o
                      relatório nem sair do programa (só o ajuste da ficha-cola escreve direto na saída de erro)
  guardar_anterior()  antes de sobrescrever: a versão anterior vai para <saida>/historico/<data-hora>/
                      (o Word não tem histórico; corrigir uma entrega não pode apagar a anterior)
  diff_por_leito()    o que mudou no texto da evolução desde a versão anterior, leito a leito
  mensagem()          rascunho de <saida>/mensagem.md, no formato das instruções do projeto:
                      1ª linha = o que saiu e quantos itens para conferir; alertas uma vez só (os já dados numa
                      entrega anterior DO MESMO PLANTÃO não voltam; de outro dia ou turno, voltam todos); "Conferir"
                      por leito; conduta com as linhas de meta numérica. A última linha é um comentário HTML com o
                      plantão (unidade, data, turno), que não aparece no markdown.
"""
import datetime as dt
import difflib
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

import conferir
import estilo as E
import ficha_cola
import motor
import office
import validar

META_NUMERICA = re.compile(r"(?i)\bmeta\b|\balvo\b|[<>]=?\s*\d|[≥≤]\s*\d")


def guardar_anterior(pasta, nomes):
    """Move os arquivos que vão ser sobrescritos para historico/<data-hora>/. Devolve a pasta ou None."""
    existentes = [Path(pasta) / n for n in nomes if (Path(pasta) / n).exists()]
    if not existentes:
        return None
    destino = Path(pasta) / "historico" / dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    destino.mkdir(parents=True, exist_ok=True)
    for arq in existentes:
        shutil.move(str(arq), destino / arq.name)
    return destino


def _por_leito(texto):
    """{leito: [linhas]}. O leito começa na dupla "99 - NOME" e "EVOLUÇÃO …"."""
    blocos, atual, linhas = {}, None, texto.splitlines()
    for linha, seguinte in zip(linhas, linhas[1:] + [""]):
        m = re.match(r"^(\S+) - ", linha)
        if m and seguinte.startswith("EVOLUÇÃO"):
            atual = m.group(1)
            blocos[atual] = []
        if atual:
            blocos[atual].append(linha)
    return blocos


def diff_por_leito(antes, depois):
    """{leito: [linhas '+'/'-']} só dos leitos que mudaram."""
    a, d = _por_leito(antes), _por_leito(depois)
    mudou = {}
    for leito in list(d) + [x for x in a if x not in d]:
        linhas = [l for l in difflib.unified_diff(a.get(leito, []), d.get(leito, []), lineterm="", n=0)
                  if l[:1] in "+-" and not l.startswith(("+++", "---"))]
        if linhas:
            mudou[leito] = linhas
    return mudou


def _plantao(plantao):
    m = plantao.get("meta") or {}
    return f"<!-- plantão: {m.get('unidade', '')} {m.get('data', '')} {m.get('turno', '')} -->"


def _alertas_ja_dados(historico, plantao):
    if not historico or not (Path(historico) / "mensagem.md").exists():
        return set()
    txt = (Path(historico) / "mensagem.md").read_text(encoding="utf-8")
    if _plantao(plantao) not in txt or "**Não entregar ainda" in txt:  # outro plantão, ou rodada não entregue
        return set()
    bloco = txt.split("**Alertas**", 1)[1].split("\n\n**", 1)[0] if "**Alertas**" in txt else ""
    return {l[2:].strip() for l in bloco.splitlines() if l.startswith("- ")}


def mensagem(plantao, avisos, arquivos, erros_conferencia=(), historico=None):
    """Texto do rascunho do chat (markdown)."""
    n = len(plantao["leitos"])
    alertas, itens_do_conferir = [], {}
    for a in avisos:
        leito, _, txt = a.partition(": ")
        if txt.startswith("ALERTA: "):
            alertas.append(f"L{leito.lstrip('L')}: {txt[len('ALERTA: '):]}")
        else:
            itens_do_conferir.setdefault(leito, []).append(txt)
    for l in plantao["leitos"]:
        alertas += [f"L{l['leito']}: {a}" for a in l.get("alertas", [])]
    vistos, novos = _alertas_ja_dados(historico, plantao), []
    for a in alertas:
        if a not in vistos and a not in novos:
            novos.append(a)
    repetidos = len(dict.fromkeys(alertas)) - len(novos)
    n_conferir = sum(len(v) for v in itens_do_conferir.values()) + len(erros_conferencia)

    nomes = ", ".join(Path(a).name for a in arquivos)
    linhas = [f"Saíram a evolução e a ficha-cola de {n} leito{'s' if n > 1 else ''} ({nomes}); "
              f"{n_conferir} {'itens' if n_conferir != 1 else 'item'} para conferir.", ""]
    if erros_conferencia:
        linhas += ["**Não entregar ainda: a conferência achou erro**"] + [f"- {e}" for e in erros_conferencia] + [""]
    if novos or repetidos:
        linhas.append("**Alertas**")
        linhas += [f"- {a}" for a in novos]
        if repetidos:
            linhas.append(f"- ({repetidos} alerta(s) já dado(s) na entrega anterior, não repetidos)")
        linhas.append("")
    if itens_do_conferir:
        linhas.append("**Conferir**")
        for leito, itens in itens_do_conferir.items():
            linhas.append(f"- {leito}: " + "; ".join(itens))
        linhas.append("")
    conduta = []
    for l in plantao["leitos"]:
        tema = ""
        for c in l.get("conduta", []):
            m = re.match(r"^\s*\d+\.\s*([^:]+):\s*(.*)$", c)
            if m:
                tema, resto = m.group(1), m.group(2)
            else:
                resto = c.strip().lstrip("- ").rstrip(";")
            if resto and META_NUMERICA.search(resto):
                conduta.append(f"- L{l['leito']} {tema}: {resto}".replace(" :", ":"))
    if conduta:
        linhas += ["**Conduta (metas)**"] + conduta
    return "\n".join(linhas).rstrip() + "\n\n" + _plantao(plantao) + "\n"


@dataclass(frozen=True)
class Rodada:
    codigo: int                  # 0 conferida; 2 recusada; reprovada: 3 (leito não coube em 1 folha) ou 4 (conferência)
    arquivos: tuple = ()         # o que se entrega (os dois .docx e o .pdf da ficha-cola); vazio se codigo != 0
    erros: tuple = ()
    avisos: tuple = ()           # da validação e do motor, ALERTA primeiro; vazio na recusada
    relatorio: str = ""          # o que o comando mostra na saída normal
    relatorio_de_erro: str = ""  # o que o comando mostra na saída de erro


def _recusada(erros, relatorio_de_erro):
    """Rodada que parou antes de gerar: nada foi escrito nem movido na pasta."""
    return Rodada(2, erros=tuple(erros), relatorio_de_erro=relatorio_de_erro)


def entregar_plantao(plantao, saida, ajuste=True):
    """Produz a entrega do plantão cru na pasta `saida`. Sem `ajuste`, a ficha-cola não é encolhida para caber em 1
    folha, só medida; e sem LibreOffice os Word saem, mas a rodada é reprovada."""
    sem_ficha = [l.get("leito", "?") for l in plantao["leitos"] if "ficha" not in l]
    if sem_ficha:
        erro = ("leito(s) " + ", ".join(sem_ficha) + " sem o bloco `ficha` (gerador/schema-plantao.md). "
                "A ficha-cola antiga foi aposentada; monte o bloco e gere de novo.")
        return _recusada([erro], "ERRO: " + erro)
    plantao, _ = motor.preparar(plantao)  # dias de ATB (início = D0) e de UTI (admissão = D1)
    erros, avisos_da_validacao = validar.validar(plantao)
    if erros:
        return _recusada(erros, "\n- ".join(["ERRO: o JSON não passou na validação (gerador/validar.py):"] + erros))
    soffice = shutil.which("soffice")
    mede_paginas = soffice and shutil.which("pdfinfo")
    if ajuste and not mede_paginas:
        erro = ("o ajuste da ficha-cola precisa do LibreOffice (soffice) e do pdfinfo (poppler-utils). "
                "Instale os dois ou rode com --sem-ajuste (a folha pode estourar).")
        return _recusada([erro], "ERRO: " + erro)

    import gerar_docx  # aqui dentro: o gerar_docx.py importa este módulo
    meta, n_leitos = plantao.get("meta", {}), len(plantao["leitos"])
    pasta = Path(saida); pasta.mkdir(parents=True, exist_ok=True)
    turno = re.sub(r"\s+", "-", meta.get("turno", "").strip().lower())
    sufixo = f"-{turno}" if turno else ""
    evo = pasta / gerar_docx.nome_arquivo(meta, "evolucoes" + sufixo, "docx")
    cola = pasta / gerar_docx.nome_arquivo(meta, "ficha-cola" + sufixo, "docx")
    # o PDF da evolução só existe solto na pasta de rodadas antigas: hoje ele fica em paginas/
    historico = guardar_anterior(pasta, [evo.name, cola.name, evo.with_suffix(".pdf").name,
                                         cola.with_suffix(".pdf").name, "mensagem.md", "evolucoes.txt"])
    gerar_docx.gerar_evolucoes(plantao, evo)
    cfg, nao_coube = ficha_cola.ajustar(plantao) if ajuste else ({}, [])
    ficha_cola.gerar(plantao, cola, cfg)
    tela_de_erro = []
    if soffice:
        office.para_pdf(cola, pasta)
    else:
        tela_de_erro.append("AVISO: sem LibreOffice, o PDF da ficha-cola não foi gerado.")
    tela = [str(evo), str(cola)]
    texto, avisos_do_motor = motor.build(plantao)
    avisos = sorted(avisos_da_validacao + avisos_do_motor, key=lambda w: "ALERTA:" not in w)  # segurança no topo
    (pasta / "evolucoes.txt").write_text(texto, encoding="utf-8")
    if avisos:
        tela += ["\nRodapé (conferir — fora do bloco):"] + ["- " + w for w in avisos]
    erros, avisos_da_conferencia, pngs = conferir.conferir(evo, cola, n_leitos)
    if not ajuste and mede_paginas:
        with tempfile.TemporaryDirectory() as tmp:
            medida = Path(tmp) / "medida.docx"
            ficha_cola.gerar(plantao, medida, cfg, folga=E.FOLGA_MEDICAO)
            n_med = ficha_cola.n_paginas(medida)
        if n_med != n_leitos:
            erros.append(f"com a folga de medição de {E.FOLGA_MEDICAO:g} cm (o Word desenha mais alto) a ficha-cola dá "
                         f"{n_med} página(s) para {n_leitos} leito(s): gere sem --sem-ajuste")
    tela.append(conferir.relatorio(erros, avisos_da_conferencia, pngs))
    if historico and (historico / "evolucoes.txt").exists():
        mudou = diff_por_leito((historico / "evolucoes.txt").read_text(encoding="utf-8"), texto)
        tela.append(f"\nVersão anterior guardada em {historico}. Mudou: "
                    + (", ".join(f"L{k} ({len(v)} linha(s))" for k, v in mudou.items()) or "nada no texto da evolução"))
        for leito, linhas in mudou.items():
            tela += [f"  L{leito}:"] + ["    " + x for x in linhas]
    erros += [f"leito {n} não coube em 1 folha" for n in nao_coube]
    msg, arquivos = pasta / "mensagem.md", (evo, cola, cola.with_suffix(".pdf"))
    msg.write_text(mensagem(plantao, avisos, arquivos, erros, historico), encoding="utf-8")
    tela.append(f"Rascunho do chat: {msg}")
    codigo = 3 if nao_coube else 4 if erros else 0
    if nao_coube:
        tela_de_erro.append("\nERRO: leito(s) " + ", ".join(nao_coube) + " não couberam em 1 folha nem em 9 pt sem "
                            "anotações. A prescrição não perde item (22/11/2026): encurte o texto das pendências e dos "
                            "exames desses leitos e gere de novo.")
    return Rodada(codigo, () if codigo else arquivos, tuple(erros), tuple(avisos),
                  "\n".join(tela), "\n".join(tela_de_erro))
