#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validar.py — confere o JSON do plantão ANTES de gerar (o checklist do docs/BRIEFING.md §5 em código).

Erros (o gerar_docx.py não gera):
  - arquivo que não existe ou não é JSON (`ler`), e JSON sem o mínimo de estrutura (`estrutura`): objeto no topo,
    `meta` objeto, `leitos` lista de objetos. Saem em uma frase, antes de qualquer outra checagem;
  - campo que o gerador exige e falta (antes dava KeyError no meio da ficha-cola); `meta.data` fora de dd/mm/aaaa
    (sem ela o motor não conta os dias); campo com tipo errado (lista onde é texto, linha da ficha fora de
    [rótulo, [itens]]) — antes estourava no meio da ficha, com a evolução já gravada. A forma de cada campo
    está no modelos.py (Pydantic), e é de lá que saem esses erros;
  - alergia diferente entre o leito e o bloco `ficha` (a ficha imprimiria a errada);
  - item de balanço fora do dicionário do motor (CANON): sairia fora da conta e o BH ficaria errado;
  - "(revisar)" em qualquer texto que vai para o bloco ou para a ficha (`avisos` e `alertas` podem).
Avisos (vão para o "Conferir"):
  - chave que o contrato não tem ("exame_fisco"): o gerador não a lê, e o texto sumiria calado;
  - "?" em texto livre, colado a número ("1?00 mg") ou no D do ATB ("D?"), e no cabeçalho (alergia, HD, disp.);
  - PROFILAXIA com item que não é TEV/LAMG; item que não vai na ficha (colírio, pele…);
  - hipóteses ou dispositivos diferentes entre leito e ficha; número do lab da ficha que não está em `laboratorio`;
    ATB da ficha que não está nas terapias (e vice-versa);
  - setas na Impressão; plano sem linha de Profilaxias; menos itens de plano que problemas na Impressão;
  - pendências fora de 3 a 7; mais de 3 alertas.

Uso: uv run python -m plantao_ao_vivo.contrato.validar plantao.json   (o gerar_docx.py chama validar() sozinho, depois do motor.preparar)
"""
import json
import re
import sys
from pathlib import Path

from plantao_ao_vivo.contrato import modelos
from plantao_ao_vivo.motor import bic
from plantao_ao_vivo.motor import build_passagem as motor
from plantao_ao_vivo.motor import peso as PESO

META_OBRIGATORIO = ("unidade", "data", "turno", "data_prescricao")
LEITO_OBRIGATORIO = ("leito", "nome", "idade_sexo", "dia_uti")
FICHA_OBRIGATORIO = ("infusoes", "sistemas", "vigiar", "lab")
# cabeçalho da ficha: no leito (fonte única) ou sobrescrito no bloco `ficha` (texto mais curto)
CABECALHO = {"alergia": "alergia", "hd": "hd", "disp": "dispositivos"}

# 22/11/2026: a ficha-cola leva TODOS os itens da prescrição, um por linha (pele, colírio, tópicos e sintomáticos
# também). A regra de 11/10/2026 que tirava esses itens acabou. ACM = a critério médico = a princípio suspenso: vai no
# bloco ACM (coluna 3 da ficha), não misturado nos sistemas.
ACM_NO_ITEM = re.compile(r"\bACM\b|a crit[ée]rio m[ée]dico", re.I)
# 02/11/2026: em TNE, a água pela sonda vai na linha DIETA da ficha (volume e frequência). Tirá-la foi erro.
TNE = re.compile(r"\b(SNE|SNG|SOG|GTT|GTM|TNE|enteral|sonda)\b", re.I)
AGUA = re.compile(r"\b[áa]gua\b", re.I)

# PROFILAXIA na ficha = só TEV e LAMG (docs/formato-entrega.md).
PROFILAXIA_TEV_LAMG = re.compile(
    r"enoxa|\bhbpm\b|clexane|heparina|\bhnf\b|fondaparinux|arixtra|dalteparina|fragmin|compress[ãa]o pneum|"
    r"\bcpi\b|meia|pantopra|pantozol|omepra|esomepra|nexium|lansopra|ranitidina|famotidina|sucralfato|\bibp\b|"
    r"\btev\b|\blamg\b", re.I)
SETAS = re.compile(r"[↑↓→]|(?<![<>=!])=(?![=>])")
DUVIDA = re.compile(r"(?<![\w])\?(?![\w])|\d\?|\?\d|\bD\?")  # "?" sozinho, colado a número, ou "D?"
# Linha Gaso: o rótulo leva a data e a hora da coleta ("Gaso (05/12 00:34):"); sem hora na fonte, "?" (05/12/2026)
GASO_LINHA = re.compile(r"(?i)\s*gaso\b")
GASO_ROTULO = re.compile(r"(?i)\s*gaso\b[^:(]*\((?=[^)]*(?:\d{1,2}:\d{2}|\?))[^)]*\)\s*:")
DATA = re.compile(r"^\s*\d{2}/\d{2}/\d{4}\s*$")
RENOMEADO = ("diagnostico", "ficha.dx")  # já saem como erro: não repetir no aviso de chave fora do contrato
FORA_DO_BLOCO = ("avisos", "alertas")  # rodapé e chat: aqui "(revisar)" não faz mal
# faixas do app calculadoras-uti (FX e VF em docs/index.html): fora delas o app também recusa a conta
FAIXA = {"kg": (30, 250), "altura_cm": (120, 230), "ampolas": (0.1, 50), "ml": (0, 1000), "ml_h": (0, 999)}


def _textos(valor):
    """Todas as strings dentro de um valor JSON."""
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, dict):
        for v in valor.values():
            yield from _textos(v)
    elif isinstance(valor, list):
        for v in valor:
            yield from _textos(v)


def _forma(leito, ficha, L):
    """Erros de forma: o que o modelos.py (o contrato) diz do leito, mais o campo que mudou de nome."""
    erros = [f"{L}: {frase}" for frase in modelos.erros_de_forma(leito)]
    if ficha.get("dx") is not None:
        erros.append(f"{L}: `ficha.dx` foi renomeado para `ficha.hd` (hipóteses diagnósticas)")
    return erros


def _numero(v):
    """Número de um campo do JSON (aceita "66,5"); outra coisa -> None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.strip().replace(",", "."))
        except ValueError:
            return None
    return None


def _na_faixa(v, chave):
    lo, hi = FAIXA[chave]
    return v is not None and lo <= v <= hi


def _horas_balanco(valor, onde):
    h = _numero(valor)
    if h is None or not 1 <= h <= 24:
        return [f"{onde}: `horas_balanco` tem de ser número de 1 a 24 (as horas que o balanço cobre; veio {valor!r})"]
    return []


def _peso(leito, meta, L):
    """`peso` = {"kg", "altura_cm", "fonte", "data" dd/mm/aaaa}; só o kg é preciso."""
    p = leito.get("peso")
    if p is None:
        return [], []
    erros, avisos = [], []
    kg = p.get("kg")
    if isinstance(kg, str) and kg.strip() == "?":
        avisos.append(f"{L}: `peso` ilegível (\"?\"): nada por kg foi calculado")
    elif not _na_faixa(_numero(kg), "kg"):
        erros.append(f"{L}: `peso`: kg tem de ser número de 30 a 250 (veio {kg!r})")
    alt = p.get("altura_cm")
    if alt is not None and not _na_faixa(_numero(alt), "altura_cm"):
        erros.append(f"{L}: `peso`: altura_cm tem de ser número de 120 a 230 (veio {alt!r})")
    d = PESO.data(p.get("data")) if p.get("data") not in (None, "") else None
    if p.get("data") not in (None, "") and d is None:
        erros.append(f"{L}: `peso`: data tem de ser dd/mm/aaaa (veio {p.get('data')!r})")
    elif d:
        hoje = motor._data(meta.get("data"))
        if hoje and d > hoje:
            erros.append(f"{L}: `peso`: data {p['data'].strip()} depois do plantão ({meta['data']})")
    return erros, avisos


# item da prescrição que não é a bomba rodando: "a critério médico", "se necessário", "SOS", "sem uso"
SE_PRECISAR = re.compile(r"\bACM\b|\bSOS\b|sem uso|se necess|a crit[ée]rio", re.I)


def _infusoes(leito, ficha, L):
    """`infusoes_continuas`: droga da tabela, diluição da prescrição e vazão; e nada repetido à mão ao lado."""
    itens = leito.get("infusoes_continuas")
    erros, avisos, ids = [], [], []
    for it in itens or []:
        nome = it.get("droga")
        onde = f"{L}: `infusoes_continuas` ({nome})"
        d = bic.achar(nome)
        if d is None:
            erros.append(f"{onde}: droga fora da tabela das calculadoras ({', '.join(sorted(bic.TABELA))}): "
                         "deixe-a na linha manual da ficha e no texto")
            continue
        if d["id"] in ids:
            avisos.append(f"{onde}: {d['nome']} duas vezes em `infusoes_continuas` (troca de diluição?): conferir")
        ids.append(d["id"])
        amp = _numero(it.get("ampolas"))
        if not _na_faixa(amp, "ampolas"):
            erros.append(f"{onde}: `ampolas` tem de ser número de 0,1 a 50 (veio {it.get('ampolas')!r})")
            amp = None
        dil, vf = it.get("diluente_ml"), it.get("volume_final_ml")
        if dil is None and vf is None:
            erros.append(f"{onde}: falta `diluente_ml ou volume_final_ml` (da prescrição): sem isso não há "
                         "concentração")
        elif dil is not None and vf is not None:
            erros.append(f"{onde}: `diluente_ml` e `volume_final_ml` juntos: use um dos dois")
        else:
            chave, v = ("diluente_ml", dil) if dil is not None else ("volume_final_ml", vf)
            n = _numero(v)
            ml_amp = _numero(it.get("ml_por_ampola")) or d["ml"]
            if not _na_faixa(n, "ml"):
                erros.append(f"{onde}: `{chave}` tem de ser número de 0 a 1.000 ml (veio {v!r})")
            elif chave == "volume_final_ml" and n > 0 and amp and n < amp * ml_amp:
                erros.append(f"{onde}: `volume_final_ml` ({motor._fmt(n)} ml) menor que o das ampolas "
                             f"({motor._fmt(amp * ml_amp)} ml)")
        for k in ("mg_por_ampola", "ml_por_ampola"):
            if it.get(k) is not None and not (_numero(it[k]) or 0) > 0:
                erros.append(f"{onde}: `{k}` tem de ser número > 0 (veio {it[k]!r})")
        mlh = it.get("ml_h")
        if isinstance(mlh, (dict, list)):
            e = [f"{L}: {frase}" for frase in modelos.frases_serie(mlh, f"infusoes_continuas.{nome}.ml_h")]
            erros += e
            celulas = (motor.por_hora(mlh) or (None, []))[1] if isinstance(mlh, dict) else mlh
            fora = [v for v in celulas if _numero(v) is not None and not _na_faixa(_numero(v), "ml_h")]
            if not e and fora:
                erros.append(f"{onde}: `ml_h` com vazão fora de 0 a 999 ml/h: {', '.join(map(str, fora))}")
        elif mlh is not None and not _na_faixa(_numero(mlh), "ml_h"):
            erros.append(f"{onde}: `ml_h` tem de ser número de 0 a 999 ml/h ou série por hora (veio {mlh!r})")

    # o motor escreve a droga (com dose) na linha DVA/SEDAÇÃO/BNM da ficha e no bloco: nada repetido à mão
    for rot, its in ficha.get("infusoes") or []:
        grupo = rot.strip().upper()
        if grupo not in bic.GRUPOS:
            continue
        for item in its:
            for i in bic.mencionadas(item):
                nome = bic.TABELA[i][0]
                if SE_PRECISAR.search(item):
                    continue
                if i in ids:
                    erros.append(f"{L}: `ficha.infusoes` linha {grupo} repete {nome} de `infusoes_continuas` (o motor "
                                 f"já escreve a droga, com a dose, nessa linha): tire o item manual \"{item[:50]}\"")
                else:
                    avisos.append(f"{L}: {nome} escrita à mão na linha {grupo} da ficha: em `infusoes_continuas` o "
                                  "motor calcula concentração e dose")
    for linha in leito.get("outros_balanco") or []:
        for i in bic.mencionadas(linha):
            if i in ids:
                erros.append(f"{L}: `outros_balanco` repete {bic.TABELA[i][0]}, que já sai calculada de "
                             f"`infusoes_continuas`: tire a linha manual \"{linha[:50]}\"")
    return erros, avisos


def _fora_do_contrato(dado, parte, onde=""):
    """Aviso de cada chave que o contrato não tem: nada a lê, então o que está nela não sai em lugar nenhum."""
    return [f"`{campo}` não é campo do contrato: nada lê essa chave (nome digitado errado?)"
            for campo in modelos.campos_desconhecidos(dado, parte, onde) if campo not in RENOMEADO]


def validar_leito(leito, meta):
    erros, avisos = [], []
    L = f"L{leito.get('leito', '?')}"
    for k in LEITO_OBRIGATORIO:
        if not leito.get(k):
            erros.append(f"{L}: falta `{k}`")
    ficha = leito.get("ficha")
    if not isinstance(ficha, dict):
        erros.append(f"{L}: falta o bloco `ficha`")
        ficha = {}
    for k in FICHA_OBRIGATORIO:
        if k not in ficha:
            erros.append(f"{L}: falta `ficha.{k}`")
    if leito.get("diagnostico") is not None:
        erros.append(f"{L}: `diagnostico` foi renomeado para `hd` (hipóteses diagnósticas)")
    forma = _forma(leito, ficha, L)
    if forma:
        return erros + forma, avisos  # o resto das checagens supõe a forma certa
    avisos += [f"{L}: {a}" for a in _fora_do_contrato(leito, modelos.Leito)]
    e, a = _coerencia(leito, ficha, L)
    erros += e; avisos += a
    for checa in (_peso(leito, meta, L), _infusoes(leito, ficha, L)):
        erros += checa[0]; avisos += checa[1]
    if "horas_balanco" in leito:
        erros += _horas_balanco(leito["horas_balanco"], L)

    for lado in ("ganhos", "perdas"):
        for item in leito.get(lado, []):
            if motor.classify(item.get("nome", "")) is None:
                erros.append(f"{L}: item de balanço \"{item.get('nome')}\" fora do dicionário do motor (CANON): "
                             "ficaria fora da conta e o BH sairia errado. Use um nome conhecido "
                             "(ex.: \"soro EV\", \"diurese SVD\") ou acrescente o termo ao CANON.")

    for campo, valor in leito.items():
        if campo in FORA_DO_BLOCO:
            continue
        for txt in _textos(valor):
            if "(revisar)" in txt.lower():
                erros.append(f"{L}: \"(revisar)\" em `{campo}`: dúvida vai para o Conferir, nunca para o bloco")
    for campo in ("alergia", "hd", "dispositivos", "dia_uti", "laboratorio", "terapias", "exame_fisico",
                  "evolucao", "impressao", "conduta", "ficha", "sup_o2", "dieta", "outros_balanco", "evacuacao"):
        for txt in _textos(leito.get(campo, [])):
            if DUVIDA.search(txt):
                avisos.append(f"{L}: \"?\" em `{campo}`: {txt[:70]}")
    for txt in leito.get("laboratorio") or []:  # 05/12/2026: a hora da coleta da gaso não sai da linha
        if GASO_LINHA.match(txt) and not GASO_ROTULO.match(txt):
            erros.append(f"{L}: linha Gaso sem a data e a hora da coleta no rótulo: escreva \"Gaso (dd/mm hh:mm): …\" "
                         f"com a do laudo; sem hora no laudo, \"Gaso (?): …\": {txt[:60]}")

    dieta = [it for rot, its in (ficha.get("infusoes") or []) if rot.strip().upper() == "DIETA" for it in its]
    if any(TNE.search(it) for it in dieta) and not any(AGUA.search(it) for it in dieta):
        avisos.append(f"{L}: DIETA em TNE sem a água pela sonda na ficha (pôr volume e frequência da prescrição; "
                      "sem água prescrita, escrever \"sem água prescrita\")")
    for rot, itens in (ficha.get("infusoes") or []) + (ficha.get("sistemas") or []):
        for it in itens:
            if ACM_NO_ITEM.search(it) and rot.strip().upper() != "ACM":
                avisos.append(f"{L}: \"{it[:50]}\" é ACM (a princípio suspenso): vai no bloco ACM, não em {rot}")
            if rot.strip().upper() == "PROFILAXIA" and not PROFILAXIA_TEV_LAMG.search(it):
                avisos.append(f"{L}: PROFILAXIA só tem TEV e LAMG; \"{it[:50]}\" vai em outro sistema")

    for linha in leito.get("impressao") or []:
        if SETAS.search(linha):
            avisos.append(f"{L}: seta ou \"=\" na Impressão (escrever a tendência em palavras): {linha[:70]}")
    conduta = leito.get("conduta") or []
    if conduta and not any("profilax" in c.lower() for c in conduta):
        avisos.append(f"{L}: plano sem a linha de Profilaxias (TEV, LAMG, cabeceira)")
    n_imp = len([x for x in (leito.get("impressao") or []) if x.strip()])
    n_plano = len([c for c in conduta if re.match(r"^\d+\.", c.strip())])
    if conduta and n_plano < n_imp:
        avisos.append(f"{L}: {n_imp} problema(s) na Impressão e só {n_plano} item(ns) no plano")
    n_vig = len(ficha.get("vigiar") or [])
    if ficha and not 3 <= n_vig <= 7:
        avisos.append(f"{L}: {n_vig} pendência(s) na ficha (o combinado é de 3 a 7)")
    if len(leito.get("alertas") or []) > 3:
        avisos.append(f"{L}: {len(leito['alertas'])} alertas (até 3, frases curtas)")
    return erros, avisos


def _norm(txt):
    return re.sub(r"[\s·,;|]+", " ", str(txt).replace("**", "")).strip().lower()


NUMERO = re.compile(r"\d+(?:[.,]\d+)*")
NOME_DROGA = re.compile(r"^\s*\**([A-Za-zÀ-ú][A-Za-zÀ-ú-]+)")


def _atbs(texto):
    """Nomes de droga (comercial e genérico entre parênteses) de um texto de ATB."""
    nomes = set()
    for generico in re.findall(r"\(([A-Za-zÀ-ú][A-Za-zÀ-ú +-]+)\)", texto):
        nomes.update(g.strip().lower() for g in generico.split("+") if g.strip())
    sem_parenteses = re.sub(r"\([^)]*\)", " ", texto)
    for parte in re.split(r"[;·]|\s\+\s", sem_parenteses):
        m = NOME_DROGA.match(parte.replace("ATB:", ""))
        if m:
            nomes.add(m.group(1).lower())
    return nomes


def _valores_num(n):
    """"141.000" -> (141000.0, 141.0); "10,10" -> (10.1,); "7,319" também 7,32 (a ficha arredonda o pH: labs_72h).
    Para comparar pelo número, não pelo texto."""
    t = n.replace(".", "").replace(",", ".") if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", n) else n.replace(",", ".")
    try:
        v = float(t)
    except ValueError:
        return ()
    return (round(v, 3), round(v / 1000, 3)) if v >= 1000 else (round(v, 3), round(v, 2), round(v * 1000, 3))


def _atuais(linha):
    """Valor atual de cada série da linha da ficha ("Hb 9,8 => 10,4 => 10,6 | Plaq 143 => 133 mil" -> 10,6 e 133):
    o primeiro número depois do último "=>" de cada trecho; trecho sem série, todos os números."""
    out = []
    for trecho in re.split(r"[|·]", linha.replace("**", "")):
        trecho = re.sub(r"\(\s*\d{1,2}\s*h\s*\)|\(\d{1,2}/\d{1,2}[^)]*\)", " ", trecho)  # "(13 h)", "(26/11)"
        if "=>" in trecho:
            n = NUMERO.findall(trecho.rsplit("=>", 1)[1])
            out += n[:1]
        else:
            out += NUMERO.findall(trecho)
    return out


def _coerencia(leito, ficha, L):
    """Cópias do mesmo dado no leito e no bloco `ficha` têm de bater."""
    erros, avisos = [], []
    for chave, campo in CABECALHO.items():
        no_leito, na_ficha = leito.get(campo), ficha.get(chave)
        if not no_leito and not na_ficha:
            erros.append(f"{L}: falta `{campo}` (ou `ficha.{chave}`)" +
                         (": se não houver alergia, escreva \"nega\"; se não souber, \"?\"" if chave == "alergia" else ""))
        elif no_leito and na_ficha and _norm(no_leito) != _norm(na_ficha):
            msg = f"{campo} diverge: leito \"{no_leito}\" × ficha \"{na_ficha}\" (a ficha imprime o da ficha)"
            (erros if chave == "alergia" else avisos).append(f"{L}: {msg}")
    lab_txt = " ".join(leito.get("laboratorio") or [])
    numeros_lab = {v for n in NUMERO.findall(lab_txt) for v in _valores_num(n)}
    # 28/11/2026: a ficha tem a série de 72 h e a evolução só anterior => atual. Confere só o valor atual de cada
    # série (o último), pelo número: 10,10 = 10,1 e 141.000 = 141 mil.
    faltam = [n for linha in (ficha.get("lab") or []) for n in _atuais(linha)
              if not (set(_valores_num(n)) & numeros_lab)]
    if lab_txt and faltam:
        avisos.append(f"{L}: lab da ficha com número que não está em `laboratorio`: {', '.join(dict.fromkeys(faltam))}")
    atb_ficha = set().union(*[_atbs(it) for rot, its in (ficha.get("infusoes") or []) + (ficha.get("sistemas") or [])
                              if rot.strip().upper() == "ATB" for it in its]) if ficha else set()
    atb_terapia = set().union(*[_atbs(t) for t in (leito.get("terapias") or []) if t.strip().upper().startswith("ATB")])
    if atb_ficha and atb_terapia and not atb_ficha & atb_terapia:
        avisos.append(f"{L}: ATB da ficha ({', '.join(sorted(atb_ficha))}) não bate com as terapias "
                      f"({', '.join(sorted(atb_terapia))})")
    elif atb_ficha and atb_terapia:
        so_terapia = {n for n in atb_terapia if n not in atb_ficha}
        so_ficha = {n for n in atb_ficha if n not in atb_terapia}
        # nomes que aparecem só de um lado e não são o genérico do outro
        if so_terapia and so_ficha:
            avisos.append(f"{L}: ATB diferente entre ficha ({', '.join(sorted(so_ficha))}) e terapias "
                          f"({', '.join(sorted(so_terapia))})")
    return erros, avisos


class Ilegivel(ValueError):
    """O arquivo do plantão não existe ou não é JSON. A mensagem é uma frase, pronta para mostrar."""


def ler(caminho):
    """Lê o JSON do plantão do disco. Arquivo que falta ou que não é JSON levanta `Ilegivel`."""
    caminho = Path(caminho)
    if not caminho.is_file():
        raise Ilegivel(f"não achei {caminho}: é o JSON do plantão, escrito depois de ler o material "
                       "(docs/schema-plantao.md)")
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        raise Ilegivel(f"{caminho} não está em UTF-8") from None
    except json.JSONDecodeError as e:
        raise Ilegivel(f"{caminho} não é um JSON válido (linha {e.lineno}, coluna {e.colno}): {e.msg}") from None


def estrutura(plantao):
    """O mínimo para o resto conseguir ler: objeto no topo, `meta` objeto e `leitos` lista de objetos.

    Devolve os erros (lista vazia = pode seguir). Tem de passar ANTES do motor.preparar e do validar(),
    que supõem esse mínimo."""
    if not isinstance(plantao, dict):
        return [f"o JSON do plantão tem de ser um objeto com `meta` e `leitos`, veio {type(plantao).__name__}"]
    erros = []
    if not isinstance(plantao.get("meta", {}), dict):
        erros.append(f"`meta` tem de ser um objeto, veio {type(plantao['meta']).__name__}")
    leitos = plantao.get("leitos", [])
    if not isinstance(leitos, list):
        erros.append(f"`leitos` tem de ser uma lista de leitos, veio {type(leitos).__name__}")
    else:
        erros += [f"leitos[{i}] tem de ser um objeto (um leito), veio {type(leito).__name__}"
                  for i, leito in enumerate(leitos) if not isinstance(leito, dict)]
    return erros


def validar(plantao):
    """Devolve (erros, avisos) do plantão inteiro."""
    erros, avisos = estrutura(plantao), []
    if erros:
        return erros, avisos  # o resto das checagens supõe a estrutura certa
    meta = plantao.get("meta", {})
    for k in META_OBRIGATORIO:
        if not meta.get(k):
            erros.append(f"meta: falta `{k}`")
    if meta.get("data") and not (isinstance(meta["data"], str) and DATA.match(meta["data"])):
        erros.append(f"meta: `data` tem de ser dd/mm/aaaa (veio \"{meta['data']}\"): sem o ano o motor não conta "
                     "os dias de ATB e de UTI")
    if "horas_balanco" in meta:
        erros += _horas_balanco(meta["horas_balanco"], "meta")
    avisos += _fora_do_contrato({k: v for k, v in plantao.items() if k != "leitos"}, modelos.Plantao)
    leitos = plantao.get("leitos", [])
    if not leitos:
        erros.append("nenhum leito no JSON")
    vistos = set()
    for leito in leitos:
        n = leito.get("leito")
        if n in vistos:
            erros.append(f"L{n}: leito repetido no JSON")
        vistos.add(n)
        e, a = validar_leito(leito, meta)
        erros += e; avisos += a
    return erros, avisos


def main():
    try:
        plantao = ler(sys.argv[1])
    except Ilegivel as ilegivel:
        print(f"ERRO: {ilegivel}")
        sys.exit(2)
    erros, avisos = estrutura(plantao), []
    if not erros:
        plantao, avisos_dias = motor.preparar(plantao)  # como no gerar_docx: dia_uti pode vir de admissao_uti
        erros, avisos = validar(plantao)
        avisos = avisos_dias + avisos
    for e in erros:
        print("ERRO: " + e)
    for a in avisos:
        print("aviso: " + a)
    print("Validação: " + ("OK" if not erros else f"{len(erros)} erro(s)"))
    sys.exit(2 if erros else 0)


if __name__ == "__main__":
    main()
