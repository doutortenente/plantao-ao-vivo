"""O JSON do painel de exames (exames-laboratorio/), com o que cada saída do Python usa.

- ler_painel(texto, modelo): PainelDaSerie (série de 72 h) ou PainelDaInternacao (planilha). Fora do formato,
  PainelRecusado, com os motivos em português.

Campo que o Python não usa é ignorado: o painel é do leitor de laudos, e ele pode ganhar campos.
"""

import re
from datetime import date, datetime
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, ValidationError

COLETA_NA_SERIE = re.compile(r"\((\d\d/\d\d \d\d:\d\d)\)")
MAXIMO_DE_MOTIVOS = 5


class PainelRecusado(ValueError):
    """O texto não é o painel de exames, ou falta nele um campo que a saída pedida usa."""


# ── tipos dos campos ─────────────────────────────────────────────────────────


def _nulo_vira_vazio(valor: Any) -> Any:
    return "" if valor is None else valor


def _nulo_vira_lista(valor: Any) -> Any:
    return [] if valor is None else valor


def _conferir_coleta(texto: str) -> str:
    datetime.strptime(f"2028 {texto}", "%Y %d/%m %H:%M")  # ano bissexto, para 29/02 valer
    return texto


def _conferir_coletas_da_serie(serie: str) -> str:
    for coleta in COLETA_NA_SERIE.findall(serie):
        _conferir_coleta(coleta)
    return serie


TextoOpcional = Annotated[str, BeforeValidator(_nulo_vira_vazio)]
HoraDaColeta = Annotated[str, Field(pattern=r"^\d\d/\d\d \d\d:\d\d$"), AfterValidator(_conferir_coleta)]
SerieDoExame = Annotated[str, AfterValidator(_conferir_coletas_da_serie)]


# ── modelos ──────────────────────────────────────────────────────────────────


class ModeloDoPainel(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True)


class PacienteDaSerie(ModeloDoPainel):
    leito: TextoOpcional = ""
    nome: TextoOpcional = ""
    # [coleta, sigla, resultado, grupo]; o valor fora do formato vira aviso na série, não recusa o painel
    valores: Annotated[list[Any], BeforeValidator(_nulo_vira_lista)]


class PainelDaSerie(ModeloDoPainel):
    pacientes: Annotated[list[PacienteDaSerie], Field(min_length=1)]


class Exame(ModeloDoPainel):
    nome: str = Field(description='ex.: "Hemoglobina (HEMOGRAMA)"')
    sigla: TextoOpcional = ""
    unidade: TextoOpcional = ""
    serie: SerieDoExame = Field(description='ex.: "35,0 (31/12 23:50) | 41,5 (02/01 00:10)"')


class Cultura(ModeloDoPainel):
    coleta: HoraDaColeta
    liberado: str | None = None
    exame: str
    resultado: str


class PedidoPendente(ModeloDoPainel):
    coleta: HoraDaColeta
    exames: list[str]


class PacienteDaInternacao(ModeloDoPainel):
    leito: str
    nome: Annotated[str, Field(pattern=r"\S")]
    nome_curto: str | None = Field(default=None, description="nome da aba; sem ele, o primeiro nome")
    desde: date = Field(description="data da internação")
    exames: list[Exame]
    culturas: Annotated[list[Cultura], BeforeValidator(_nulo_vira_lista)] = []
    pendentes: Annotated[list[PedidoPendente], BeforeValidator(_nulo_vira_lista)] = []
    pendentes_da_internacao: Annotated[list[PedidoPendente], BeforeValidator(_nulo_vira_lista)] = []


class PainelDaInternacao(ModeloDoPainel):
    gerado_em: datetime
    referencia: datetime
    plantao: str | None = Field(default=None, description='no título, ex.: "UTI 2 · plantão noturno 19/12/2026"')
    pacientes: Annotated[list[PacienteDaInternacao], Field(min_length=1)]


# ── leitura ──────────────────────────────────────────────────────────────────


def ler_painel[Painel: (PainelDaSerie, PainelDaInternacao)](texto: str, modelo: type[Painel]) -> Painel:
    try:
        return modelo.model_validate_json(texto)
    except ValidationError as recusa:
        motivos = [_motivo(erro) for erro in recusa.errors(include_url=False)]
        # sem encadear: a mensagem do pydantic repete o valor recusado, que pode ser dado do paciente
        raise PainelRecusado("; ".join(motivos[:MAXIMO_DE_MOTIVOS])) from None


def _motivo(erro: Any) -> str:
    """ "falta pacientes[1].valores"."""
    campo = "".join(f"[{parte + 1}]" if isinstance(parte, int) else f".{parte}" for parte in erro["loc"]).lstrip(".")
    match erro["type"]:
        case "json_invalid":
            return "não é um JSON válido"
        case "missing":
            return f"falta {campo}"
        case "too_short":
            return "nenhum paciente"
        case _:
            return f"{campo} fora do formato".strip()
