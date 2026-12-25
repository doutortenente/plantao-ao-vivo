# -*- coding: utf-8 -*-
"""Converte as unidades da fonte para as do banco SASI, calcula o P/F e confere a PAM.

Entrada: um objeto, ou uma lista deles (um por coleta ou por hora), só com o que a fonte traz. Número com ponto, ou com
vírgula entre aspas ("1,8"), sem separador de milhar. "180.000" pode ser milhar ou decimal: em plaq e leuco, e na cr em
µmol/L, é recusado. É decimal em ×10³/µL ou começando por 0 ("0,500"). Campo null fica de fora.

  gotas_min | microgotas_min                bomba ou equipo em gotas: sai `ml_h`
  cr, cr_unidade                            creatinina: sai `cr` em mg/dl (sem unidade, acima de 50 é µmol/L)
  plaq, plaq_unidade; leuco, leuco_unidade  saem em ×10³/µL (sem unidade, pela grandeza do número)
  po2, fio2, gaso                           sai `pf_ratio`; fio2 em % ou em fração; gaso "arterial" ou "venosa"
  lactato_mg_dl                             sai `lactato` em mmol/L
  pas, pad, pam                             sai `pam_calculada`; pam a mais de 15 mmHg dela vai para revisão

Unidades: cr "mg/dl" ou "µmol/L"; plaq e leuco "/µL", "/mm3" ou ×10³ ("×10³/µL", "10^3/mm3", "mil/mm³"). A unidade
escrita decide a conta; em plaq e leuco, o número fora da grandeza dela vai para revisão.

Saída: os valores, mais `requires_review` (os campos a marcar), `missing`, `plaq_unit_ambiguous` e `warnings` (para
source.warnings). Sem `--json`, lê a entrada padrão. Código 2: entrada fora da forma; a mensagem cita o campo.

Uso: python3 gerador/motor/conversoes.py --json '{"cr": 150, "po2": 100, "fio2": 40, "gaso": "arterial"}'
"""
import argparse
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal

NUMEROS = ("gotas_min", "microgotas_min", "cr", "plaq", "leuco", "po2", "fio2", "lactato_mg_dl", "pas", "pad", "pam")
UNIDADES = {"cr_unidade": {"mg/dl": 1, "umol/l": Decimal("88.4")},
            **{k: {"/ul": 1000, "/mm3": 1000, "x10^3/ul": 1} for k in ("plaq_unidade", "leuco_unidade")}}
GASO = ("arterial", "venosa")
GOTAS_POR_ML, MICROGOTAS_POR_ML = 20, 60
LACTATO_MMOL = Decimal("0.111")  # mg/dl -> mmol/L
PAM_TOLERANCIA = 15
MIL_MAX = 1000  # plaquetas ou leucócitos em ×10³/µL a partir daqui: o número contradiz a unidade


class Recusada(ValueError):
    """Entrada fora da forma."""


def _numero(campo, v):
    texto = str(v).strip().replace(",", ".")
    if isinstance(v, bool) or not re.fullmatch(r"\d+(\.\d+)?", texto):
        raise Recusada(f"`{campo}`: {v!r} não é número (use 1.8 ou \"1,8\", sem separador de milhar)")
    return Decimal(texto)


def _recusar_milhar(campo, v, divisor):
    """Recusa o número que pode ser milhar com separador ou decimal; `divisor` é o da unidade escrita na fonte."""
    texto = str(v).strip().replace(",", ".")
    if divisor == 1 or (divisor is None and campo == "cr") or not re.fullmatch(r"\d{1,3}\.\d{3}", texto):
        return
    if not texto.startswith("0"):
        decimal = "" if divisor == 1000 else f" ou {texto.rstrip('0').rstrip('.')} (decimal)"  # em /mm3, só milhar
        raise Recusada(f"`{campo}`: {v} parece milhar; escreva sem o separador de milhar: "
                       f"{texto.replace('.', '')} (milhar){decimal}")
    if divisor:
        raise Recusada(f"`{campo}`: {v} não combina com a unidade escrita; confira a unidade na fonte")


def _divisor(campo, v):
    """Por quanto dividir o valor nesta unidade; None sem unidade."""
    if v is None:
        return None
    chave = str(v).lower().replace(" ", "")
    for de, para in (("µ", "u"), ("μ", "u"), ("×", "x"), ("³", "^3"), ("mm^3", "mm3")):
        chave = chave.replace(de, para)
    chave = re.sub(r"^(?:x?10[\^*]?3|mil)/(?:ul|mm3)$", "x10^3/ul", chave)
    if chave not in UNIDADES[campo]:
        raise Recusada(f"`{campo}`: {v!r} fora da lista ({', '.join(UNIDADES[campo])})")
    return UNIDADES[campo][chave]


def _arred(v, casas):
    v = v.quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP)
    return int(v) if v == v.to_integral_value() else float(v)


def _original(v):
    return int(v) if v == v.to_integral_value() else float(v)


def converter(dados):
    if not isinstance(dados, dict):
        raise Recusada("cada registro é um objeto {campo: valor}")
    dados = {k: v for k, v in dados.items() if v is not None}
    for k in dados:
        if k not in (*NUMEROS, *UNIDADES, "gaso"):
            raise Recusada(f"`{k}`: campo desconhecido")
    x = {k: _numero(k, dados[k]) for k in NUMEROS if k in dados}
    unidade = {k: _divisor(k, dados.get(k)) for k in UNIDADES}
    for k in ("cr", "plaq", "leuco"):
        if k in x:
            _recusar_milhar(k, dados[k], unidade[f"{k}_unidade"])
    saida, revisar, faltam, avisos = {}, [], [], []

    if "gotas_min" in x and "microgotas_min" in x:
        raise Recusada("`gotas_min` e `microgotas_min` no mesmo registro: um registro por equipo")
    for campo, por_ml in (("gotas_min", GOTAS_POR_ML), ("microgotas_min", MICROGOTAS_POR_ML)):
        if campo in x:
            saida["ml_h"] = _arred(x[campo] * 60 / por_ml, 1)

    if "cr" in x:
        por = unidade["cr_unidade"] or (Decimal("88.4") if x["cr"] > 50 else 1)
        saida["cr"] = _original(x["cr"]) if por == 1 else _arred(x["cr"] / por, 2)
        if por != 1:
            avisos.append(f"creatinina {dados['cr']} em µmol/L: convertida para {saida['cr']} mg/dl")

    for campo, nome, ate, acima in (("plaq", "plaquetas", 1000, 10000), ("leuco", "leucócitos", 100, 1000)):
        if campo not in x:
            continue
        escrita = unidade[f"{campo}_unidade"]
        por = escrita or (1 if x[campo] < ate else 1000 if x[campo] > acima else None)
        saida[campo] = _original(x[campo] / (por or 1))
        if por is None:
            if campo == "plaq":
                saida["plaq_unit_ambiguous"] = True
            revisar.append(campo)
            avisos.append(f"{nome} {dados[campo]} sem unidade: ficou o valor da fonte")
        elif (escrita == 1 and x[campo] >= MIL_MAX) or (escrita == 1000 and x[campo] < ate):
            revisar.append(campo)
            avisos.append(f"{nome} {dados[campo]} não combina com a unidade {dados[f'{campo}_unidade']}: confira na fonte")

    if "gaso" in dados and dados["gaso"] not in GASO:
        raise Recusada(f"`gaso`: {dados['gaso']!r} fora da lista ({', '.join(GASO)})")
    if "po2" in x:
        saida["pf_ratio"] = None
        faltam = [k for k in ("fio2", "gaso") if k not in dados]
        fio2 = x.get("fio2")
        fracao = fio2 if fio2 is None or fio2 <= 1 else fio2 / 100
        if dados.get("gaso") == "venosa":
            faltam = []
            avisos.append("gasometria venosa: sem P/F")
        elif faltam:
            avisos.append(f"P/F sem conta: falta {' e '.join(faltam)}")
        elif not Decimal("0.21") <= fracao <= 1:
            revisar.append("fio2")
            avisos.append(f"FiO2 {dados['fio2']} fora de 21 a 100%: sem P/F")
        else:
            saida["pf_ratio"] = _arred(x["po2"] / fracao, 0)

    if "lactato_mg_dl" in x:
        saida["lactato"] = _arred(x["lactato_mg_dl"] * LACTATO_MMOL, 1)

    if all(k in x for k in ("pas", "pad", "pam")):
        conta = (x["pas"] + 2 * x["pad"]) / 3
        saida["pam_calculada"] = _arred(conta, 0)
        if abs(x["pam"] - conta) > PAM_TOLERANCIA:
            revisar.append("pam")
            avisos.append(f"PAM {dados['pam']} a mais de {PAM_TOLERANCIA} mmHg da conta ({saida['pam_calculada']})")

    if faltam:
        saida["missing"] = faltam
    if revisar:
        saida["requires_review"] = revisar
    return {**saida, "warnings": avisos}


def main():
    ap = argparse.ArgumentParser(description="Conversões da ingestão SASI", epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", help="os valores da fonte; sem isto, lê a entrada padrão")
    a = ap.parse_args()
    try:
        # parse_float=str guarda o número como escrito: 180.000 sem aspas também é visto como milhar
        dados = json.loads(a.json if a.json is not None else sys.stdin.read(), parse_float=str)
        saida = [converter(d) for d in dados] if isinstance(dados, list) else converter(dados)
    except (Recusada, json.JSONDecodeError) as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 2
    print(json.dumps(saida, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
