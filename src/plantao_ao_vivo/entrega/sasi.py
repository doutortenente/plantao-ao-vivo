# -*- coding: utf-8 -*-
"""
sasi.py — os números do plantão com os nomes de campo do SASI, um arquivo por leito.

Só escreve arquivo em <pasta>/sasi/: não grava no Supabase nem fala com ele. A gravação segue sendo do deploy,
com o pedido dele (.claude/skills/sasi-ingest-export). O que sai daqui é a conta pronta: quem monta o deploy copia
estes números em vez de contar a folha de novo.

Cada leito-NN.json traz só o que o motor contou e o que a meta do plantão diz:

  target             unidade e leito como o SASI escreve ("UTI2", "UTI2-L07"); o paciente é achado no deploy
  evolucao_snapshot  data_plantao, turno, hemo (mínimo e máximo de PAS, PAD, PAM e FC) e renal (diurese, horas, BH)
  janelas_24h        uma linha por sinal vital: máximo, mínimo, quantas aferições e quantas fora do limiar
  warnings           o que ficou de fora e por quê

O resto do que o SASI guarda (texto da evolução, eventos, pendências, gravidade, tipo de nota, confiança da
leitura) não é conta: segue vindo de quem leu a folha, como a skill manda.

Os nomes de coluna, os tipos de sinal vital, as unidades e a janela das 07 às 07 h foram conferidos no banco do
SASI em 11/12/2026 (tabelas janelas_24h, evolucoes e pacientes).
"""
import copy
import datetime as dt
import json
import re
from pathlib import Path

from plantao_ao_vivo import banco
from plantao_ao_vivo.motor import build_passagem as motor

PASTA = "sasi"
UNIDADES = ("UTI2", "UTI3", "UTI4")
TIPO = {"PAS": "pas", "PAD": "pad", "PAM": "pam", "FC": "fc", "FR": "fr", "SpO2": "spo2", "TAX": "temp", "Dx": "dx"}
HEMO = {"PAS": ("pa_sys_min", "pa_sys_max"), "PAD": ("pa_dia_min", "pa_dia_max"),
        "PAM": ("pam1", "pam2"),  # no SASI, pam1 é o MÍNIMO e pam2 o máximo
        "FC": ("fc_min", "fc_max")}
TURNO = {"diurno": "diurna", "noturno": "noturna"}
BRASILIA = dt.timezone(dt.timedelta(hours=-3))  # sem horário de verão desde 2019
JANELA = re.compile(r"(\d{2}) - (\d{2}) h")


class Erro(Exception):
    """O plantão não diz o que o SASI precisa. A mensagem é a frase que vai para a tela."""


def _numero(nome, v):
    """O número como o motor o mostra: TAX com uma casa, o resto inteiro. None fica None."""
    if v is None:
        return None
    return float(f"{v:.1f}") if nome == "TAX" else round(v)


def _texto(v):
    """Número em texto, como o SASI guarda no resumo da evolução: "88", "-450", "36.5"."""
    return str(int(v)) if float(v).is_integer() else f"{v:.1f}"


def identidade(meta):
    """{"data": date, "uti": "UTI2" | None} da meta do plantão. Sem a data como dd/mm/aaaa, Erro: a janela dos
    sinais vitais sai dela. Unidade que o SASI não tem fica None (vira aviso no arquivo)."""
    try:
        data = dt.datetime.strptime(str(meta.get("data") or "").strip(), "%d/%m/%Y").date()
    except ValueError:
        raise Erro(f"a data do plantão ({meta.get('data')!r}) não está como dd/mm/aaaa: nada foi escrito") from None
    uti = banco.unidade(meta.get("unidade"))
    return {"data": data, "uti": uti if uti in UNIDADES else None}


def turno(leito, meta):
    """ "diurna" ou "noturna", pelo turno do leito ou da meta. Outro turno: Erro."""
    dito = str(leito.get("turno") or meta.get("turno") or "").strip().lower()
    if dito not in TURNO:
        raise Erro(f"o turno do plantão ({dito!r}) não é diurno nem noturno: nada foi escrito")
    return TURNO[dito]


def janela(jan, leito, meta, data, turno_sasi):
    """(início, fim) da janela dos sinais vitais, com data e hora de Brasília, ou None quando não dá para saber.

    A folha do dia começa às 07 h. Na evolução diurna é a folha que fechou de manhã (07 h da véspera às 07 h do dia
    do plantão); na noturna, a do próprio dia (docs/BRIEFING.md). "24 h" é a folha inteira; "07 - 19 h" são as
    horas da folha. Janela pedida à mão (recorte, ou janela diferente de 24 h no JSON) não diz de que dia é."""
    pedida = str(leito.get("janela") or meta.get("janela") or "24 h").strip()
    if leito.get("recorte") or meta.get("recorte") or not re.fullmatch(r"24\s*h(oras)?", pedida, re.I):
        return None
    dia = data if turno_sasi == "noturna" else data - dt.timedelta(days=1)
    base = dt.datetime.combine(dia, dt.time(7), BRASILIA)
    if jan == "24 h":
        return base, base + dt.timedelta(hours=24)
    m = JANELA.fullmatch(jan)
    if not m:
        return None
    inicio, fim = motor._pos(m.group(1)), motor._pos(m.group(2))
    if fim <= inicio:
        return None
    return base + dt.timedelta(hours=inicio), base + dt.timedelta(hours=fim)


def do_leito(leito, meta):
    """O que vai para o arquivo de um leito. `leito` é o do JSON já validado; a meta, a do plantão."""
    quem = identidade(meta)
    turno_sasi = turno(leito, meta)
    if motor.evolucao_noturna(leito, meta):  # a noite conta 07 - 19 h; cortar de novo o que já veio cortado não muda
        leito = copy.deepcopy(leito)
        motor.recorta_dia(leito)
    conta = motor.compute_leito(leito, meta)
    numero = banco.leito(leito.get("leito"))
    avisos = []
    if not quem["uti"]:
        avisos.append(f"unidade {meta.get('unidade')!r} não é UTI2, UTI3 nem UTI4: `target.uti` ficou vazio")

    jan = conta["janela"]
    limites = janela(jan, leito, meta, quem["data"], turno_sasi)
    if limites is None:
        avisos.append(f"janela \"{jan}\" pedida à mão: as linhas de janelas_24h saem sem início e fim")
    elif limites[1] - limites[0] != dt.timedelta(hours=24):
        avisos.append(f"janela {jan}: até 11/12/2026 a tabela janelas_24h só tinha janelas de 24 h (07 às 07 h); "
                      "decidir no deploy se estas linhas entram")
    inicio, fim = (x.isoformat() for x in limites) if limites else (None, None)

    linhas = conta["secoes"][0][1]
    vitais = leito.get("vitais") or {}
    janelas, hemo = [], {}
    for nome in motor.ORDEM_VITAIS:
        if nome not in vitais:
            continue
        c = motor.contagem_vital(nome, vitais[nome])
        if c is None:
            avisos.append(f"{nome}: sem as aferições uma a uma (só máximo e mínimo, ou ilegível): fora do arquivo")
            continue
        if c["ilegiveis"]:
            avisos.append(f"{nome}: {c['ilegiveis']} aferição(ões) ilegível(is) fora da contagem")
        for lado, v in (("máximo", c["max"]), ("mínimo", c["min"])):
            if v is None:
                avisos.append(f"{nome}: o {lado} na folha é um limite (\"<\" ou \">\"), sem número: ficou vazio")
        linha = {"tipo": TIPO[nome], "janela_inicio": inicio, "janela_fim": fim,
                 "valor_max": _numero(nome, c["max"]), "valor_min": _numero(nome, c["min"]), "n_total": c["n"],
                 "n_fora_baixo": None, "limiar_baixo": None, "n_fora_alto": None, "limiar_alto": None,
                 "fonte": "claude_ocr", "confidence": None,
                 "source_text": next((l for l in linhas if l.startswith(f"{nome}: ")), None)}
        for comp, limiar, vezes in c["fora"]:
            lado = "baixo" if comp == "lt" else "alto"
            linha[f"n_fora_{lado}"], linha[f"limiar_{lado}"] = vezes, limiar
        janelas.append(linha)
        if nome in HEMO:
            for chave, v in zip(HEMO[nome], (c["min"], c["max"])):
                if v is not None:
                    hemo[chave] = _texto(_numero(nome, v))

    renal = {}
    bal = conta["balanco"]
    diurese = [ml for item, ml in bal["itens_perda"] if motor.DIURESE.search(item)]
    if diurese:
        renal["diurese"] = _texto(sum(diurese))
        horas = motor.horas_do_balanco(leito, meta, jan)
        if horas:
            renal["diureseHoras"] = _texto(horas)
        else:
            avisos.append(f"diurese sem as horas que cobre (janela \"{conta['janela_balanco']}\"): "
                          "`diureseHoras` ficou de fora")
    if leito.get("ganhos") or leito.get("perdas"):
        renal["bh"] = _texto(bal["balanco"])

    return {
        "feito_por": "plantao_ao_vivo.entrega.sasi",
        "plantao": {"unidade": meta.get("unidade"), "data": meta.get("data"),
                    "turno": leito.get("turno") or meta.get("turno"), "leito": numero, "nome": leito.get("nome"),
                    "janela": jan, "janela_balanco": conta["janela_balanco"]},
        "target": {"uti": quem["uti"], "leito": f"{quem['uti']}-L{numero}" if quem["uti"] else None,
                   "paciente_id": None},
        "evolucao_snapshot": {"data_plantao": quem["data"].isoformat(), "turno": turno_sasi, "hemo": hemo,
                              "renal": renal},
        "janelas_24h": janelas,
        "warnings": avisos,
    }


def escrever(plantao, pasta):
    """Escreve <pasta>/sasi/leito-NN.json para cada leito do plantão e tira de lá o leito-*.json que não é deste
    plantão (leito que saiu). Devolve {"pasta", "leitos": [(número, arquivo, avisos)], "linhas"}."""
    meta = plantao.get("meta") or {}
    prontos = [do_leito(leito, meta) for leito in plantao.get("leitos") or []]  # primeiro tudo; depois o disco
    destino = Path(pasta) / PASTA
    destino.mkdir(parents=True, exist_ok=True)
    leitos = []
    for pronto in prontos:
        arquivo = destino / f"leito-{pronto['plantao']['leito']}.json"
        arquivo.write_text(json.dumps(pronto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        leitos.append((pronto["plantao"]["leito"], arquivo, pronto["warnings"]))
    escritos = {arquivo for _, arquivo, _ in leitos}
    for velho in destino.glob("leito-*.json"):
        if velho not in escritos:
            velho.unlink()
    return {"pasta": destino, "leitos": leitos, "linhas": sum(len(p["janelas_24h"]) for p in prontos)}
