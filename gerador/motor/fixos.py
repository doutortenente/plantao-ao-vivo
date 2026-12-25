# -*- coding: utf-8 -*-
"""
fixos.py — os blocos fixos da evolução: cabeçalho, abertura com os problemas, antecedentes, dispositivos, uso e exames
complementares. Vêm da evolução anterior (gerador/evolucao_anterior.py); o motor só escreve na forma do
docs/BRIEFING.md e conta o que muda sozinho: o dia de UTI na abertura e o D do antibiótico.

Cada função recebe o leito do JSON e devolve as linhas do bloco. Campo que o leito não traz = linha que não sai: o
motor não escreve "Não." do que ninguém informou (quem cobra o campo é o validador).

  cabecalho(leito, meta) -> ("99 - NOME", "EVOLUÇÃO DIURNA UTI 2 01/01/26")
  abertura(leito), antecedentes(leito), dispositivos(leito), uso(leito, data), exames_complementares(leito) -> [linhas]
  disp_da_ficha(leito) -> "CVC VJID 01/01  ·  SVD 30/12", os dispositivos presentes na linha "Disp." da ficha-cola
  avisos(leito, data) -> [o que saiu "?" ou precisa de conferência]
  sem_tipografia(linha) -> a linha sem o que não conta como diferença (espaços e ponto final)
`data` é a do plantão (`meta.data`).

`linhas_da_fonte` do leito traz as linhas de peso, alergias e uso que a evolução anterior escreve em outra forma
("ALERGIAS: Nega.", itens do Uso com "||") e o valor que cada uma diz. A linha sai como está enquanto o valor for o
mesmo, com o D do antibiótico contado de novo onde ela o traz; mudou o valor, sai a forma do motor.
"""
import datetime as dt
import re

import peso as PESO

TURNOS = {"diurno": "DIURNA", "noturno": "NOTURNA"}
# "D3 UTI", "D3", "3º dia UTI" e "3º dia". O ordinal do dia hospitalar ("10º DH, 3º dia UTI",
# "10º D.I.H.") e o do pós-operatório ("5º PO", "5º DPO", "5º pós-operatório") não são o dia de UTI.
OUTRO_DIA = r"\bD\.?\s?(?:I\.?\s?)?H\b|\b(?:D\.?\s?)?P\.?\s?O\.?i?\b|\bp[óo]s\b|\bhosp"
DIA_UTI = (re.compile(r"\bD\s*(\d+)\s*UTI\b", re.I), re.compile(r"^\s*D\s*(\d+)\s*$", re.I),
           re.compile(r"(?<![\d?])(\d+)\s*º(?:(?!" + OUTRO_DIA + r")[^\d,;|/()])*\bUTI\b", re.I),
           re.compile(r"^\s*(\d+)\s*º(?:\s*dia)?\s*$", re.I))
DATA_COM_ANO = re.compile(r"^\s*(\d{1,2})/(\d{1,2})/(?:\d{2})?(\d{2})\s*$")
# o D escrito na linha da fonte, com o início ao lado: "(D2, I: 30/12/25"
D_ESCRITO = re.compile(r"(\(\s*)D\s?(?:\d+|\?)(?=\s*,\s*(?:D?I\s*:\s*)?(\d{2}/\d{2}/(?:\d{2}){1,2}|\?))", re.I)
# o dispositivo que entrou no lugar, no fim da linha em texto: "=> SNG (07/06/25)", "=> PICC (MSD - 07/06/25)". Com
# período no parêntese, ele também já saiu
TROCA_EM_TEXTO = re.compile(r"=>\s*([^()|]+?)\s*\((?:((?:(?!\d{2}/\d{2}|\?)[^()])+?)\s+[-–—]\s+)?"
                            r"(\d{2}/\d{2}(?:/(?:\d{2}){1,2})?|\?)\)\s*\.?$")


# ── datas e linhas ───────────────────────────────────────────────────────────
def ler_data(txt, ref=None):
    """'01/01/2026' ou '30/12' (ano tirado de ref: a data mais recente que não passa de ref)."""
    m = re.match(r"^\s*(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?", str(txt or ""))
    if not m:
        return None
    d, mes, ano = int(m.group(1)), int(m.group(2)), m.group(3)
    if ano:
        ano = int(ano) + (2000 if len(ano) == 2 else 0)
    elif ref:
        ano = ref.year if (mes, d) <= (ref.month, ref.day) else ref.year - 1
    else:
        return None
    try:
        return dt.date(ano, mes, d)
    except ValueError:
        return None


def _curta(txt):
    """Data como a evolução escreve: "30/12/2025" -> "30/12/25". "30/12" e "?" ficam como vieram; vazio -> "?"."""
    m = DATA_COM_ANO.match(str(txt or ""))
    return f"{int(m.group(1)):02d}/{int(m.group(2)):02d}/{m.group(3)}" if m else str(txt or "?").strip()


def _periodo(inicio, fim):
    """"28/12 a 30/12/25"; o ano do início só aparece quando é outro."""
    inicio, fim = _curta(inicio), _curta(fim)
    if len(inicio) == len(fim) == 8 and inicio[-3:] == fim[-3:]:
        inicio = inicio[:5]
    return f"{inicio} a {fim}"


def com_recuo(linha):
    """Subitem "=>" com os três espaços na frente; as outras linhas, sem espaço nas pontas."""
    linha = str(linha).strip()
    return "   " + linha if linha.startswith("=>") else linha


def sem_tipografia(linha):
    """A linha com um espaço só entre as palavras e sem o ponto final: "SVD - Não ." e "SVD - Não" são a mesma."""
    return re.sub(r"\s*\.$", "", " ".join(str(linha).split()))


def _da_fonte(leito, valores):
    """{campo: linha da evolução anterior}, das `linhas_da_fonte` que ainda dizem o mesmo que `valores`."""
    linhas = {}
    for item in leito.get("linhas_da_fonte") or []:
        if item["campos"] and all(c in valores and valores[c] == v for c, v in item["campos"].items()):
            linhas.update(dict.fromkeys(item["campos"], com_recuo(item["linha"])))
    return linhas


def _linhas(valor):
    """Campo de texto do leito em linhas: lista, ou string com quebras. Linha vazia fica de fora."""
    valor = valor.split("\n") if isinstance(valor, str) else valor or []
    return [com_recuo(l) for l in valor if str(l).strip()]


# ── cabeçalho e abertura ─────────────────────────────────────────────────────
def cabecalho(leito, meta):
    """(linha do paciente, título): "99 - NOME" e "EVOLUÇÃO DIURNA UTI 2 01/01/26"."""
    numero = str(leito.get("leito", "?"))
    turno = str(leito.get("turno") or meta.get("turno") or "").strip()
    titulo = ["EVOLUÇÃO", TURNOS.get(turno.lower(), turno.upper()), str(meta.get("unidade") or "").strip(),
              _curta(meta["data"]) if meta.get("data") else ""]
    return (f"{numero.zfill(2) if numero.isdigit() else numero} - {leito.get('nome') or leito.get('iniciais') or '?'}",
            " ".join(p for p in titulo if p))


def _idade(leito):
    """A idade de `idade_sexo` ("60M", "60 anos"); com dúvida na leitura ("6?M") -> None."""
    m = re.match(r"\s*(\d{1,3})(?![\d?])", str(leito.get("idade_sexo") or ""))
    return m.group(1) if m else None


def _dia_de_uti(leito):
    for forma in DIA_UTI:
        m = forma.search(str(leito.get("dia_uti") or ""))
        if m:
            return m.group(1)
    return None


def abertura(leito):
    """A frase da internação e os problemas numerados; "=>" é subitem do problema de cima."""
    problemas = _linhas(leito.get("problemas"))
    if not problemas:
        return []
    internacao = str(leito.get("internacao") or "internação em UTI").strip()
    if not re.search(r"\bquadros? de$", internacao, re.I):  # "internação UTI devido quadro de" já traz o conector
        internacao += " por quadro de"
    linhas = [f"Paciente de {_idade(leito) or '?'} anos, em {_dia_de_uti(leito) or '?'}º dia de {internacao}:"]
    n = 0
    for p in problemas:
        if not p.startswith("   =>"):
            n += 1
            p = f"{n}. " + re.sub(r"^\d+\.\s+", "", p)
        linhas.append(p)
    return linhas


# ── antecedentes ─────────────────────────────────────────────────────────────
def _numero(n):
    return f"{round(n, 1):g}".replace(".", ",")


# os blocos na ordem do docs/BRIEFING.md (parte 3), pelo campo do leito; `peso_kg` leva também a altura
ORDEM_ANTECEDENTES = ("historia", "antecedentes", "peso_kg", "muc", "alergia")


def _ordem_dos_antecedentes(da_fonte):
    """A ordem da evolução anterior (`ordem_antecedentes`). O bloco que ela não tinha entra depois do que o antecede no
    BRIEFING."""
    ordem = list(dict.fromkeys(da_fonte or ()))
    anterior = None
    for bloco in ORDEM_ANTECEDENTES:
        if bloco not in ordem:
            ordem.insert(ordem.index(anterior) + 1 if anterior else 0, bloco)
        anterior = bloco
    return ordem


def antecedentes(leito):
    """História, antecedentes, peso e altura, medicações e alergias. O texto, o rótulo e a ordem são os da fonte."""
    kg, altura = PESO.medidas(leito)
    medidas = ([f"Peso: {_numero(kg)} kg"] if kg else []) + ([f"Altura: {_numero(altura)} cm"] if altura else [])
    alergia = str(leito.get("alergia") or "").strip()
    da_fonte = _da_fonte(leito, leito)
    linhas = {campo: _linhas(leito.get(campo)) for campo in ("historia", "antecedentes", "muc")}
    linhas["peso_kg"] = [" | ".join(medidas)] if medidas else []
    do_peso = [da_fonte.get(campo) for campo, valor in (("peso_kg", kg), ("altura_cm", altura)) if valor]
    if all(do_peso):  # medida que a fonte não trazia: a linha inteira volta para a forma do motor
        linhas["peso_kg"] = list(dict.fromkeys(do_peso))
    linhas["alergia"] = [da_fonte.get("alergia") or f"Alergias: {alergia[:1].upper()}{alergia[1:]}"] if alergia else []
    return [linha for bloco in _ordem_dos_antecedentes(leito.get("ordem_antecedentes")) for linha in linhas[bloco]]


# ── dispositivos ─────────────────────────────────────────────────────────────
def _itens_de_dispositivo(leito):
    """Lista do contrato; o texto único do contrato antigo só serve à ficha-cola."""
    itens = leito.get("dispositivos")
    return itens if isinstance(itens, list) else []


def _dispositivo(d):
    sitio = f"{d['sitio']} - " if d.get("sitio") else ""
    if d.get("fim"):
        linha = f"{d['nome']} - Não ({sitio}{_periodo(d.get('inicio'), d['fim'])})"
    elif d.get("inicio"):
        linha = f"{d['nome']} - Sim ({sitio}{_curta(d['inicio'])})"
    else:
        linha = f"{d['nome']} - Não."
    troca = d.get("troca")
    return linha + (f" => {troca['nome']} ({_curta(troca.get('data'))})" if troca else "")


def dispositivos(leito):
    """Um por linha: sem datas = ausente; com início = presente; com fim = retirado; linha livre sai como está."""
    return [_dispositivo(d) if isinstance(d, dict) else com_recuo(d) for d in _itens_de_dispositivo(leito)]


def _presente_em_texto(linha):
    """O que a linha livre diz que está no paciente: ela inteira; da que diz "- Não", só o que entrou no lugar."""
    linha = str(linha).strip()
    if not re.search(r"\s[-–—]\s*N[ãa]o\b", linha, re.I):
        return linha
    m = TROCA_EM_TEXTO.search(linha)
    return " ".join(x for x in (m[1], m[2], m[3][:5]) if x) if m else ""


def disp_da_ficha(leito):
    """Linha "Disp." da ficha-cola: só o que está no paciente ("CVC VJID 01/01"). Na troca, o novo; a linha livre vai
    inteira, menos a que diz "- Não". O texto do contrato antigo passa como está."""
    if isinstance(leito.get("dispositivos"), str):
        return leito["dispositivos"]
    presentes = []
    for d in _itens_de_dispositivo(leito):
        if not isinstance(d, dict):
            presentes.append(_presente_em_texto(d))
        elif d.get("troca"):
            presentes.append(f"{d['troca']['nome']} {_curta(d['troca'].get('data'))[:5]}")
        elif d.get("inicio") and not d.get("fim"):
            presentes.append(" ".join(x for x in (d["nome"], d.get("sitio"), _curta(d["inicio"])[:5]) if x))
    return "  ·  ".join(p for p in presentes if p)


# ── uso ──────────────────────────────────────────────────────────────────────
def _dia_do_atb(inicio, data):
    """(D, início escrito por inteiro) pela data do plantão (início = D0); sem conta possível -> (None, como veio).
    Início sem ano que daria mais de 60 dias também não tem conta: o ano seria inventado (a regra de `dias_atb`)."""
    plantao = ler_data(data)
    comeco = ler_data(inicio, plantao) if plantao else None
    if not comeco or comeco > plantao:
        return None, _curta(inicio)
    n = (plantao - comeco).days
    if n > 60 and not ler_data(inicio):  # ler_data sem ref só lê data com ano
        return None, _curta(inicio)
    return n, f"{comeco:%d/%m/%y}"


def _com_o_d(linha, data):
    """A linha da fonte com o D do antibiótico contado de novo, onde ela o escreve."""
    def contado(m):
        n = _dia_do_atb(m[2], data)[0]
        return f"{m[1]}D{'?' if n is None else n}"
    return D_ESCRITO.sub(contado, linha)


def _antibioticos(atbs, data):
    """"Tazocin + Azitromicina (D2, I: 30/12/25 - Atual)": quem começou no mesmo dia divide o parêntese."""
    grupos = {}
    for a in atbs:
        grupos.setdefault(_dia_do_atb(a.get("inicio"), data), []).append(a["nome"])
    return " + ".join(f"{' + '.join(nomes)} (D{'?' if n is None else n}, I: {inicio} - Atual)"
                      for (n, inicio), nomes in grupos.items())


def _previo(a):
    inicio, fim = _curta(a.get("inicio")), _curta(a.get("fim"))
    return f"{a['nome']} ({inicio} Apenas)" if inicio == fim != "?" else f"{a['nome']} ({inicio} a {fim})"


def uso(leito, data):
    """Bloco Uso, um item por linha: nome e datas. A dose do antibiótico fica no Plano; a da droga vasoativa, em
    Infusões."""
    u = leito.get("uso") or {}
    itens = {}
    for chave, rotulo in (("dva", "Drogas Vasoativas"), ("sedacao", "Sedação")):
        if chave in u:
            itens[chave] = f"{rotulo}: " + (" + ".join(u[chave]) if u[chave] else "Não.")
    if "antibioticos" in u:
        itens["antibioticos"] = "Antibióticos: " + (f"Sim - {_antibioticos(u['antibioticos'], data)}"
                                                    if u["antibioticos"] else "Não.")
    if u.get("antibioticos_previos"):
        itens["antibioticos_previos"] = com_recuo("=> Prévios: "
                                                  + " // ".join(_previo(a) for a in u["antibioticos_previos"]))
    itens.update({c: f"{r}: {'Sim' if u[c] else 'Não'}." for c, r in (("npt", "NPT"), ("tne", "TNE")) if c in u})
    if u.get("hemocomponentes"):
        itens["hemocomponentes"] = "Hemocomponentes: " + " + ".join(f"{h['item']} ({_curta(h.get('data'))})"
                                                                    for h in u["hemocomponentes"])
    # a linha da fonte com mais de um item sai uma vez, no lugar do primeiro deles
    da_fonte = {c: _com_o_d(x, data) for c, x in _da_fonte(leito, u).items() if c in itens}
    return list(dict.fromkeys({**itens, **da_fonte}.values()))


# ── exames complementares ────────────────────────────────────────────────────
def exames_complementares(leito):
    """Uma linha por exame, como veio; "=>" é subitem e linha terminada em ":" é título de grupo."""
    return _linhas(leito.get("exames_complementares"))


# ── o que vai para o Conferir ────────────────────────────────────────────────
def avisos(leito, data):
    out = []
    if abertura(leito):
        if not _idade(leito):
            out.append(f"idade ilegível em `idade_sexo` (\"{leito.get('idade_sexo') or ''}\"): a abertura saiu com \"?\"")
        if not _dia_de_uti(leito):
            out.append(f"dia de UTI ilegível em `dia_uti` (\"{leito.get('dia_uti') or ''}\"): a abertura saiu com \"?\"")
    for d in _itens_de_dispositivo(leito):
        if isinstance(d, dict) and not d.get("inicio") and (d.get("sitio") or d.get("fim") or d.get("troca")):
            como = "retirado com o início \"?\"" if d.get("fim") else "ausente"
            out.append(f"{d['nome']} sem data de início em `dispositivos`: saiu como {como}, conferir")
    for a in (leito.get("uso") or {}).get("antibioticos") or []:
        n, inicio = _dia_do_atb(a.get("inicio"), data)
        if n is None:
            out.append(f"ATB {a['nome']} com início ilegível, depois do plantão ou sem o ano há mais de 60 dias "
                       f"({inicio}): D não calculado, conferir a data")
        elif n > 60:
            out.append(f"ATB {a['nome']} há {n} dias (I: {inicio}): conferir a data de início")
    return out
