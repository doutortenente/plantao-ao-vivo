#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
contrato.py — o contrato do JSON do plantão: carrega o esquema (gerador/contrato/plantao.schema.json), confere a
estrutura de um plantão e escreve a tabela de campos do guia (gerador/schema-plantao.md).

  carregar() -> dict                        o esquema
  ler_arquivo(caminho) -> plantao           arquivo que não é JSON: diz onde quebrou e sai com 2
  validar_estrutura(plantao) -> [erros]     cada erro com o caminho do campo e o que ele tem de ser
  tabela_de_campos() -> str                 markdown, tirado do esquema
  atualizar_guia()                          reescreve a tabela entre as marcas do guia

O validador cobre a parte do JSON Schema que o esquema usa (PALAVRAS), sem dependência nova; o CI confere o veredito
dele contra o `jsonschema` (tests/test_contrato.py). A regra de conteúdo (dose no Uso, item de balanço fora do
dicionário…) é do validar.py.

Uso: python3 gerador/contrato.py --doc   (depois de mudar o esquema)
"""
import json
import re
import sys
from collections import namedtuple
from functools import lru_cache
from pathlib import Path

PASTA = Path(__file__).resolve().parent
ESQUEMA = PASTA / "contrato" / "plantao.schema.json"
GUIA = PASTA / "schema-plantao.md"
VERSAO = 2
MARCAS = ("<!-- campos:início -->", "<!-- campos:fim -->")

ANOTACOES = {"$schema", "$defs", "title", "description"}
PALAVRAS = ANOTACOES | {"$ref", "type", "properties", "required", "additionalProperties", "items", "prefixItems", "enum",
                        "const", "pattern", "minItems", "maxItems", "minimum", "maximum", "oneOf", "anyOf"}
TIPOS = {"string": "texto", "number": "número", "integer": "número inteiro", "boolean": "true ou false",
         "array": "lista", "object": "objeto", "null": "null"}
CONTRATO_MUDOU = (f"meta: o contrato do JSON mudou: escreva \"contrato\": {VERSAO} em `meta` e monte os leitos pelo guia "
                  "gerador/schema-plantao.md (entraram `problemas`, `historia`, `antecedentes`, `muc`, `uso`, "
                  "`exames_complementares` e `fontes`; `dispositivos` virou lista)")
# campo do leito que tem outro lugar no contrato
TROCADOS = {
    "diagnostico": "o nome é `hd` (hipóteses diagnósticas)",
    "peso": "use os dois números `peso_kg` e `altura_cm`",
    "uso_nao_lido": "passe cada linha para `uso`",
    "laboratorio_anterior": "o valor anterior entra na série de `laboratorio`",
    "impressao_anterior": "a leitura do dia vai em `impressao`",
    "documento": "vai em `fontes.blocos_fixos`",
    "data": "vai em `fontes.blocos_fixos`",
}

SINAIS = ("os sinais são PAS, PAD, PAM, FC, FR, SpO2, TAX e Dx; outra medida da folha vai em `outros_balanco` (a "
          "temperatura é TAX e a saturação, SpO2)")

Erro = namedtuple("Erro", "caminho regra texto")  # caminho até o campo; regra = palavra do esquema que ele fere


@lru_cache(maxsize=1)
def _esquema():
    return json.loads(ESQUEMA.read_text(encoding="utf-8"))


def carregar():
    """O esquema do contrato (JSON Schema 2020-12)."""
    return _esquema()


def ler_arquivo(caminho):
    """O plantão do arquivo. O que não é JSON em UTF-8 sai com código 2 e uma linha que diz onde está o erro."""
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        onde = f"linha {e.lineno}, coluna {e.colno} ({e.msg})"
    except UnicodeDecodeError as e:
        onde = f"não está em UTF-8 (byte {e.start})"
    print(f"ERRO: o arquivo não é JSON válido: {onde}: {caminho}", file=sys.stderr)
    sys.exit(2)


# ── estrutura ────────────────────────────────────────────────────────────────
def _definicao(ref):
    return _esquema()["$defs"][ref.removeprefix("#/$defs/")]


def _do_tipo(valor, tipo):
    if tipo in ("number", "integer"):
        return (isinstance(valor, (int, float)) and not isinstance(valor, bool)
                and (tipo == "number" or float(valor).is_integer()))
    return isinstance(valor, {"string": str, "boolean": bool, "array": list, "object": dict, "null": type(None)}[tipo])


def _igual(a, b):
    """Igualdade do JSON: 2 = 2.0, e true não é 1."""
    return a == b and isinstance(a, bool) == isinstance(b, bool)


def _tipos(esquema):
    t = esquema["type"]
    return t if isinstance(t, list) else [t]


def _forma(esquema):
    """O que o campo tem de ser, em palavras: o `title` do esquema, os valores aceitos ou o tipo."""
    if "title" in esquema:
        return esquema["title"]
    if "$ref" in esquema:
        return _forma(_definicao(esquema["$ref"]))
    if "const" in esquema:
        return json.dumps(esquema["const"], ensure_ascii=False)
    if "enum" in esquema:
        return " ou ".join(json.dumps(v, ensure_ascii=False) for v in esquema["enum"])
    if "type" in esquema:
        return " ou ".join(TIPOS[t] for t in _tipos(esquema))
    return " ou ".join(_forma(r) for r in esquema.get("oneOf") or esquema.get("anyOf") or [])


def _veio(valor):
    if isinstance(valor, (list, dict)):
        return "uma lista" if isinstance(valor, list) else "um objeto"
    txt = json.dumps(valor, ensure_ascii=False)
    return txt if len(txt) <= 60 else txt[:57] + "…\""


def _tem_de_ser(valor, esquema, caminho, regra):
    return Erro(caminho, regra, f"tem de ser {_forma(esquema)} (veio {_veio(valor)})")


def _falta(caminho, campo, esquema):
    descricao = esquema.get("properties", {}).get(campo, {}).get("description")
    return Erro(caminho + (campo,), "required", descricao or "")


def _das_formas(valor, esquema, caminho):
    """oneOf / anyOf. Só uma forma é do tipo do valor: os erros são os dela, que dizem o que mudar."""
    regra = "oneOf" if "oneOf" in esquema else "anyOf"
    formas = [_erros(valor, forma, caminho) for forma in esquema[regra]]
    certas = formas.count([])
    if certas == 1 or (certas and regra == "anyOf"):
        return []
    if certas:
        return [Erro(caminho, regra, "casa com mais de uma forma do contrato")]
    do_tipo = [erros for erros in formas if not any(e.caminho == caminho and e.regra == "type" for e in erros)]
    if len(do_tipo) == 1:
        return do_tipo[0]
    if all(e.regra == "required" for erros in do_tipo for e in erros) and do_tipo:
        faltam = " ou ".join(f"falta `{e.caminho[-1]}`" for erros in do_tipo for e in erros)
        return [Erro(caminho, regra, faltam)]
    return [_tem_de_ser(valor, esquema, caminho, "type")]


def _erros(valor, esquema, caminho=()):
    """Os erros de `valor` diante de `esquema`, na ordem dos campos do esquema."""
    out = []
    if "$ref" in esquema:
        out += _erros(valor, _definicao(esquema["$ref"]), caminho)
        if any(e.caminho == caminho and e.regra == "type" for e in out):
            return out
    if "type" in esquema and not any(_do_tipo(valor, t) for t in _tipos(esquema)):
        return [_tem_de_ser(valor, esquema, caminho, "type")]
    if "const" in esquema and not _igual(valor, esquema["const"]):
        out.append(_tem_de_ser(valor, esquema, caminho, "const"))
    if "enum" in esquema and not any(_igual(valor, v) for v in esquema["enum"]):
        out.append(_tem_de_ser(valor, esquema, caminho, "enum"))
    if "pattern" in esquema and isinstance(valor, str) and not re.search(esquema["pattern"], valor):
        out.append(_tem_de_ser(valor, esquema, caminho, "pattern"))
    if _do_tipo(valor, "number") and not (esquema.get("minimum", valor) <= valor <= esquema.get("maximum", valor)):
        out.append(_tem_de_ser(valor, esquema, caminho, "minimum"))
    if isinstance(valor, list):
        out += _erros_da_lista(valor, esquema, caminho)
    if isinstance(valor, dict):
        out += _erros_do_objeto(valor, esquema, caminho)
    if "oneOf" in esquema or "anyOf" in esquema:
        out += _das_formas(valor, esquema, caminho)
    return out


def _erros_da_lista(valor, esquema, caminho):
    out = []
    minimo, maximo = esquema.get("minItems", 0), esquema.get("maxItems")
    if len(valor) < minimo:
        out.append(Erro(caminho, "minItems", f"precisa de {minimo} {'item' if minimo == 1 else 'itens'} ou mais"))
    if maximo is not None and len(valor) > maximo:
        out.append(Erro(caminho, "maxItems", f"tem de ser {_forma(esquema)} (veio com {len(valor)} itens)"))
    primeiros = esquema.get("prefixItems", [])
    for i, item in enumerate(valor):
        do_item = primeiros[i] if i < len(primeiros) else esquema.get("items")
        if do_item is not None:
            out += _erros(item, do_item, caminho + (i,))
    return out


def _erros_do_objeto(valor, esquema, caminho):
    campos, demais = esquema.get("properties", {}), esquema.get("additionalProperties", True)
    out = [_falta(caminho, c, esquema) for c in esquema.get("required", []) if c not in valor]
    for campo, regra in campos.items():
        if campo in valor:
            out += _erros(valor[campo], regra, caminho + (campo,))
    for campo in valor:
        if campo in campos or demais is True:
            continue
        if demais is False:
            out.append(Erro(caminho + (campo,), "additionalProperties", "está fora do contrato"))
        else:
            out += _erros(valor[campo], demais, caminho + (campo,))
    return out


def _onde(caminho, plantao):
    """(de quem é o campo, o campo): ("L99", "uso.antibioticos[1].inicio")."""
    quem, resto = "plantão", caminho
    if caminho[:1] == ("meta",) and len(caminho) > 1:
        quem, resto = "meta", caminho[1:]
    elif caminho[:1] == ("leitos",) and len(caminho) > 1:
        leito = plantao["leitos"][caminho[1]]
        numero = leito.get("leito") if isinstance(leito, dict) else None
        quem = f"L{numero}" if isinstance(numero, (str, int)) and str(numero).strip() else f"leitos[{caminho[1]}]"
        resto = caminho[2:]
    return quem, "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in resto).lstrip(".")


def _mensagem(erro, plantao):
    quem, campo = _onde(erro.caminho, plantao)
    if erro.regra == "required":
        return f"{quem}: falta `{campo}`" + (f": {erro.texto}" if erro.texto else "")
    dica = None
    if erro.regra == "additionalProperties":
        if len(erro.caminho) == 3:
            dica = TROCADOS.get(erro.caminho[-1])
        elif erro.caminho[-2] == "vitais":
            dica = SINAIS
    if campo:
        campo = f"`{campo}`: " if erro.texto.startswith("falta") else f"`{campo}` "
    return f"{quem}: {campo}{erro.texto}" + (f": {dica}" if dica else "")


def validar_estrutura(plantao):
    """Os erros de estrutura do plantão (campo que falta, tipo trocado, chave desconhecida, data fora da forma), em
    português e com o caminho do campo; [] quando ele está no contrato. A versão errada vem primeiro."""
    erros = _erros(plantao, _esquema())
    da_versao = [e for e in erros if e.caminho == ("meta", "contrato")]
    return ([CONTRATO_MUDOU] if da_versao else []) + [_mensagem(e, plantao) for e in erros if e not in da_versao]


# ── guia ─────────────────────────────────────────────────────────────────────
def _aberto(esquema):
    """O esquema com o `$ref` aberto; o que o campo diz (description, minItems) vale sobre a definição."""
    return {**_aberto(_definicao(esquema["$ref"])), **esquema} if "$ref" in esquema else esquema


def _campos(esquema, prefixo=""):
    """(nome com o caminho, forma, obrigatório, descrição) de cada campo do objeto e dos objetos dentro dele."""
    for campo, regra in esquema["properties"].items():
        aberto = _aberto(regra)
        yield (prefixo + campo, _forma(regra), campo in esquema.get("required", []), aberto.get("description", ""))
        if regra.get("$ref") == "#/$defs/ficha":  # tem tabela própria
            continue
        dentro, sufixo = aberto, "."
        if "items" in aberto:
            dentro, sufixo = _aberto(aberto["items"]), "[]."
            dentro = next((f for f in dentro.get("oneOf", []) if "properties" in f), dentro)
        if "properties" in dentro:
            yield from _campos(dentro, prefixo + campo + sufixo)


def tabela_de_campos():
    """As tabelas de campos do contrato (meta, leito e ficha), em markdown."""
    blocos = []
    for titulo, nome in (("`meta`", "meta"), ("Cada leito (`leitos[]`)", "leito"),
                         ("Bloco da ficha-cola (`leitos[].ficha`)", "ficha")):
        linhas = [f"### {titulo}", "", "| Campo | Forma | Obrigatório | O que é |", "|---|---|---|---|"]
        for campo, forma, obrigatorio, descricao in _campos(_esquema()["$defs"][nome]):
            linhas.append(" | ".join([f"| `{campo}`", forma.replace("|", "\\|"), "sim" if obrigatorio else "",
                                      descricao.replace("|", "\\|")]) + " |")
        blocos.append("\n".join(linhas))
    return "\n\n".join(blocos)


def atualizar_guia(guia=GUIA):
    """Reescreve a tabela entre as marcas do guia; o resto do arquivo fica como está."""
    texto = Path(guia).read_text(encoding="utf-8")
    inicio, fim = MARCAS
    if texto.count(inicio) != 1 or texto.count(fim) != 1:
        raise ValueError(f"{guia}: faltam as marcas {inicio} e {fim}")
    antes, resto = texto.split(inicio)
    depois = resto.split(fim)[1]
    Path(guia).write_text(f"{antes}{inicio}\n{tabela_de_campos()}\n{fim}{depois}", encoding="utf-8")


def main():
    if sys.argv[1:] != ["--doc"]:
        sys.exit(f"Uso: python3 {sys.argv[0]} --doc")
    atualizar_guia()


if __name__ == "__main__":
    main()
