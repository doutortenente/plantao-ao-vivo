"""Número brasileiro, data e hora da folha de controle: ler o que vem no JSON e escrever o que vai para o papel."""

import re
from datetime import date
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation

from babel.numbers import NumberFormatError, format_decimal, parse_decimal

IDIOMA = "pt_BR"
GRUPOS_DE_MILHAR = re.compile(r"[+-]?\d{1,3}(\.\d{3})+(,\d+)?")
ABAIXO_OU_ACIMA = re.compile(r"([<>])(\d+(?:[.,]\d+)?)")
DATA = re.compile(r"\s*(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?")
HORA = re.compile(r"(\d{1,2})(?:\s*h(?:\s*\d{2})?|:\d{2})?")  # "7", "07", "7h", "7h30", "07:30"

# O dia da folha começa às 07 h e termina às 06 h do dia seguinte.
ORDEM_DAS_HORAS_DA_FOLHA = (*range(7, 24), *range(0, 7))


def ler_numero(texto: str | int | float | None, *, ponto_e_milhar: bool = False) -> Decimal | None:
    """Número de uma célula; ilegível ("?"), vazio ou não numérico dá None.

    O ponto é decimal ("7.31"), menos em volume (`ponto_e_milhar`), onde "1.450" é mil quatrocentos e cinquenta.
    "< 20" vale 19,9 e "> 500" vale 500,1, para a conta das flags.
    """
    if texto is None or isinstance(texto, bool):
        return None
    if not isinstance(texto, str):
        return _decimal_finito(str(texto))
    limpo = texto.strip().replace(" ", "")
    if ponto_e_milhar and GRUPOS_DE_MILHAR.fullmatch(limpo):
        limpo = limpo.replace(".", "")
    if limite := ABAIXO_OU_ACIMA.fullmatch(limpo):
        margem = Decimal("-0.1") if limite[1] == "<" else Decimal("0.1")
        return Decimal(limite[2].replace(",", ".")) + margem
    return _decimal_finito(limpo)


def _decimal_finito(texto: str) -> Decimal | None:
    try:
        numero = parse_decimal(texto.replace(".", ","), locale=IDIOMA, strict=True)
    except (NumberFormatError, InvalidOperation):
        return None
    return numero if numero.is_finite() else None


def escrever_numero(
    valor: float | Decimal | None,
    *,
    casas_minimas: int = 0,
    casas_maximas: int = 2,
    milhar: bool = True,
    meio_para_cima: bool = True,
) -> str:
    """Número no padrão brasileiro ("1.450", "7,31"), sem zero à direita além de `casas_minimas`; None dá "?".

    Arredonda o valor binário do float, como o app das calculadoras. Com `meio_para_cima=False`, o meio exato vai
    para o par: é o arredondamento de vitais, balanço e débito urinário.
    """
    if valor is None:
        return "?"
    casas_maximas = max(casas_minimas, casas_maximas)
    arredondado = Decimal(float(valor)).quantize(
        Decimal(1).scaleb(-casas_maximas), rounding=ROUND_HALF_UP if meio_para_cima else ROUND_HALF_EVEN
    )
    casas = "0" * casas_minimas + "#" * (casas_maximas - casas_minimas)
    sem_zero_negativo = arredondado + 0
    return format_decimal(
        sem_zero_negativo, format=f"#,##0.{casas}" if casas else "#,##0", locale=IDIOMA, group_separator=milhar
    )


def ler_data(texto: str | None, referencia: date | None = None) -> date | None:
    """Data de "dd/mm/aaaa", "dd/mm/aa" ou "dd/mm"; sem ano, a mais recente que não passa da `referencia`."""
    partes = DATA.match(texto or "")
    if not partes:
        return None
    dia, mes = int(partes[1]), int(partes[2])
    if partes[3]:
        ano = int(partes[3]) + (2000 if len(partes[3]) == 2 else 0)
    elif referencia:
        ano = referencia.year if (mes, dia) <= (referencia.month, referencia.day) else referencia.year - 1
    else:
        return None
    try:
        return date(ano, mes, dia)
    except ValueError:
        return None


def hora_da_folha(texto: str | int) -> int | None:
    """Hora cheia da coluna da folha: "7h30" é 7 e "24" é 0; o que não é hora dá None."""
    partes = HORA.fullmatch(str(texto).strip())
    if not partes or int(partes[1]) > 24:
        return None
    return int(partes[1]) % 24
