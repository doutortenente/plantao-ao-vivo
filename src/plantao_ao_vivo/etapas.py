# -*- coding: utf-8 -*-
"""
etapas.py — o que acontece depois que o JSON do plantão está escrito, uma função por etapa.

  ler()       o arquivo do plantão tem de existir e ser JSON
  validar()   JSON sem o bloco `ficha` ou fora do contrato não segue
  gerar()     guarda a versão anterior e escreve a evolução, a ficha-cola e o PDF da ficha
  calcular()  o texto das evoluções e os avisos do rodapé (a conta é toda do motor)
  conferir()  fonte, tamanho, cor, texto proibido, 1 folha por leito e os PNG de cada página
  entregar()  evolucoes.txt, o que mudou desde a versão anterior e o rascunho do chat (mensagem.md)
  liberar()   a entrega só sai se todo leito coube em 1 folha e a conferência não achou erro

O comando de sempre (`python -m plantao_ao_vivo.gerador.gerar_docx`) e o do Kedro (`kedro run`) chamam estas
mesmas funções, na mesma ordem. As funções não escrevem na tela: devolvem o resultado, e quem chama conta.
Etapa que não pode seguir levanta `Parou`, com o código de saída do comando:
2 = arquivo que falta ou não é JSON, JSON sem `ficha` ou fora do contrato, ou falta o LibreOffice;
3 = algum leito não coube em 1 folha; 4 = a conferência achou erro.
"""
import re
import shutil
import tempfile
from pathlib import Path

from plantao_ao_vivo.contrato import validar as contrato
from plantao_ao_vivo.entrega import entrega
from plantao_ao_vivo.gerador import conferir as conferencia
from plantao_ao_vivo.gerador import estilo as E
from plantao_ao_vivo.gerador import ficha_cola, gerar_docx, office
from plantao_ao_vivo.motor import build_passagem as motor


class Parou(Exception):
    """A etapa não pode seguir. `codigo` é o código de saída do comando (2, 3 ou 4; 5 no `exames`)."""

    def __init__(self, mensagem, codigo):
        super().__init__(mensagem)
        self.codigo = codigo


def ler(caminho):
    """Devolve o JSON do plantão que está em `caminho`."""
    try:
        return contrato.ler(caminho)
    except contrato.Ilegivel as ilegivel:
        raise Parou(f"ERRO: {ilegivel}.", 2) from None


def validar(plantao):
    """Devolve (plantão com os dias calculados, avisos da validação). Erro = não gera."""
    fora = contrato.estrutura(plantao)
    if fora:
        raise Parou("\n".join(["ERRO: o JSON não passou na validação (contrato/validar.py):"]
                              + ["- " + e for e in fora]), 2)
    sem_ficha = [str(l.get("leito", "?")) for l in plantao.get("leitos", []) if "ficha" not in l]
    if sem_ficha:
        raise Parou("ERRO: leito(s) " + ", ".join(sem_ficha) + " sem o bloco `ficha` (docs/schema-plantao.md). "
                    "A ficha-cola antiga foi aposentada; monte o bloco e gere de novo.", 2)
    pronto, _ = motor.preparar(plantao)  # dias de ATB (início = D0) e de UTI (admissão = D1)
    erros, avisos = contrato.validar(pronto)
    if erros:
        raise Parou("\n".join(["ERRO: o JSON não passou na validação (contrato/validar.py):"]
                              + ["- " + e for e in erros]), 2)
    return pronto, avisos


def gerar(pronto, saida, sem_ajuste=False):
    """Escreve os dois Word (e o PDF da ficha-cola) em `saida`; a versão anterior vai antes para historico/.

    Com o ajuste (padrão), cada leito é medido no LibreOffice para a ficha caber em 1 folha.
    Devolve {"evolucoes", "ficha", "pdf" (None sem LibreOffice), "nao_coube" (leitos), "historico" (pasta ou None)}."""
    soffice = shutil.which("soffice")
    if not sem_ajuste and not (soffice and shutil.which("pdfinfo")):
        raise Parou("ERRO: o ajuste da ficha-cola precisa do LibreOffice (soffice) e do pdfinfo (poppler-utils). "
                    "Instale os dois (bash scripts/preparar_nuvem.sh --aqui) ou gere sem o ajuste: --sem-ajuste no "
                    "gerar_docx, --params=sem_ajuste=true no kedro run (a folha pode estourar).", 2)
    meta = pronto.get("meta", {})
    pasta = Path(saida)
    pasta.mkdir(parents=True, exist_ok=True)
    turno = re.sub(r"\s+", "-", meta.get("turno", "").strip().lower())
    sufixo = f"-{turno}" if turno else ""
    evo = pasta / gerar_docx.nome_arquivo(meta, "evolucoes" + sufixo, "docx")
    cola = pasta / gerar_docx.nome_arquivo(meta, "ficha-cola" + sufixo, "docx")
    historico = entrega.guardar_anterior(pasta, [evo.name, cola.name, evo.with_suffix(".pdf").name,
                                                 cola.with_suffix(".pdf").name, "mensagem.md", "evolucoes.txt"])
    gerar_docx.gerar_evolucoes(pronto, evo)
    cfg, nao_coube = ({}, []) if sem_ajuste else ficha_cola.ajustar(pronto)
    ficha_cola.gerar(pronto, cola, cfg)
    if soffice:
        office.para_pdf(cola, pasta)
    return {"evolucoes": evo, "ficha": cola, "pdf": cola.with_suffix(".pdf") if soffice else None,
            "nao_coube": nao_coube, "historico": historico}


def calcular(plantao):
    """Devolve (texto das evoluções, avisos do rodapé). Recebe o JSON como foi escrito: o motor prepara."""
    return motor.build(plantao)


def juntar_avisos(da_validacao, do_motor):
    """Os avisos do plantão numa lista só, com os de segurança (ALERTA) no topo do Conferir."""
    return sorted(list(da_validacao) + list(do_motor), key=lambda w: "ALERTA:" not in w)


def conferir(pronto, gerado, sem_ajuste=False):
    """Confere os dois Word. Devolve {"erros", "avisos", "pngs"}.

    Erro aqui não levanta `Parou`: a entrega ainda escreve o mensagem.md dizendo o que falta, e o `liberar` para.
    Sem o ajuste, a ficha é medida uma vez com a folga de medição (o Word desenha mais alto que o LibreOffice)."""
    n_leitos = len(pronto["leitos"])
    erros, avisos, pngs = conferencia.conferir(gerado["evolucoes"], gerado["ficha"], n_leitos)
    if sem_ajuste and shutil.which("soffice") and shutil.which("pdfinfo"):
        with tempfile.TemporaryDirectory() as tmp:
            medida = Path(tmp) / "medida.docx"
            ficha_cola.gerar(pronto, medida, {}, folga=E.FOLGA_MEDICAO)
            n_med = ficha_cola.n_paginas(medida)
        if n_med != n_leitos:
            erros.append(f"com a folga de medição de {E.FOLGA_MEDICAO:g} cm (o Word desenha mais alto) a ficha-cola dá "
                         f"{n_med} página(s) para {n_leitos} leito(s): gere sem --sem-ajuste")
    return {"erros": erros, "avisos": avisos, "pngs": pngs}


def entregar(pronto, texto, avisos, gerado, conferido):
    """Escreve evolucoes.txt e mensagem.md ao lado dos Word.

    Devolve {"mensagem": caminho do rascunho, "mudou": linhas que contam o que mudou desde a versão anterior
    (lista vazia quando não havia versão anterior)}."""
    pasta, historico = gerado["ficha"].parent, gerado["historico"]
    (pasta / "evolucoes.txt").write_text(texto, encoding="utf-8")
    mudou = []
    if historico and (historico / "evolucoes.txt").exists():
        por_leito = entrega.diff_por_leito((historico / "evolucoes.txt").read_text(encoding="utf-8"), texto)
        mudou.append(f"\nVersão anterior guardada em {historico}. Mudou: "
                     + (", ".join(f"L{k} ({len(v)} linha(s))" for k, v in por_leito.items())
                        or "nada no texto da evolução"))
        for leito, linhas in por_leito.items():
            mudou += [f"  L{leito}:", "\n".join("    " + x for x in linhas)]
    arquivos = [gerado["evolucoes"], gerado["ficha"], gerado["ficha"].with_suffix(".pdf")]
    erros = conferido["erros"] + [f"leito {n} não coube em 1 folha" for n in gerado["nao_coube"]]
    msg = pasta / "mensagem.md"
    msg.write_text(entrega.mensagem(pronto, avisos, arquivos, erros, historico), encoding="utf-8")
    return {"mensagem": msg, "mudou": mudou}


def liberar(gerado, conferido):
    """Saída diferente de 0 = não entregar. Chamar depois do `entregar`: o mensagem.md já diz o que falta."""
    if gerado["nao_coube"]:
        raise Parou("ERRO: leito(s) " + ", ".join(gerado["nao_coube"]) + " não couberam em 1 folha nem em 9 pt sem "
                    "anotações. A prescrição não perde item (22/11/2026): encurte o texto das pendências e dos exames "
                    "desses leitos e gere de novo.", 3)
    if conferido["erros"]:
        raise Parou(f"ERRO: a conferência achou {len(conferido['erros'])} erro(s), listados acima e no mensagem.md: "
                    "não entregar.", 4)
