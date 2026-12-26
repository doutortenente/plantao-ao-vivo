"""Contrato do JSON do plantão: que campos existem, o tipo, o que é obrigatório e a faixa de cada número.

Aqui não entra regra clínica que cruza campos (alergia contra prescrição, droga fora da tabela, leito repetido...).
O JSON leva os números crus da folha: a célula fica como foi escrita, inclusive o "?" do ilegível.
"""

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Discriminator,
    Field,
    Tag,
    ValidationError,
    model_validator,
)

from plantao.numeros_e_datas import escrever_numero, hora_da_folha, ler_numero

CHAVES_DO_AGREGADO = {"max", "min", "flag"}
DATA_COM_ANO = re.compile(r"\s*\d{2}/\d{2}/\d{4}\s*")
CAMPOS_APOSENTADOS = {
    "diagnostico": "`diagnostico` foi renomeado para `hd` (hipóteses diagnósticas)",
    "ficha.dx": "`ficha.dx` foi renomeado para `ficha.hd` (hipóteses diagnósticas)",
    "peso": "`peso` saiu do formato: use os dois números `peso_kg` e `altura_cm`",
}


class ContratoInvalido(ValueError):
    """O JSON não segue o contrato; `erros` traz uma mensagem por problema."""

    def __init__(self, erros: list[str]):
        super().__init__("\n".join(erros))
        self.erros = erros


# ── conferência de cada tipo de campo ────────────────────────────────────────


def _numero_do_campo(valor: Any) -> float | None:
    """Número de um campo ("66,5" vale). "< 20" e "1 450" só valem em célula da folha."""
    if isinstance(valor, str) and re.search(r"[<>\s]", valor.strip()):
        return None
    numero = ler_numero(valor) if isinstance(valor, int | float | str) else None
    return None if numero is None else float(numero)


def _na_faixa(minimo: float, maximo: float) -> Callable[[Any], float]:
    def conferir(valor: Any) -> float:
        numero = _numero_do_campo(valor)
        if numero is None or not minimo <= numero <= maximo:
            raise ValueError(f"fora da faixa {escrever_numero(minimo)}-{escrever_numero(maximo)}")
        return numero

    return conferir


def _na_faixa_ou_ilegivel(minimo: float, maximo: float) -> Callable[[Any], float | str]:
    conferir_numero = _na_faixa(minimo, maximo)

    def conferir(valor: Any) -> float | str:
        ilegivel = isinstance(valor, str) and valor.strip() == "?"
        return "?" if ilegivel else conferir_numero(valor)

    return conferir


def _maior_que_zero(valor: Any) -> float:
    numero = _numero_do_campo(valor)
    if numero is None or numero <= 0:
        raise ValueError("tem de ser número maior que 0")
    return numero


def _conferir_celula(valor: Any) -> Any:
    if isinstance(valor, str) or (isinstance(valor, int | float) and ler_numero(valor) is not None):
        return valor
    raise ValueError("com célula que não é número nem texto")


def _conferir_flag(flag: Any) -> Any:
    vezes = flag.values() if isinstance(flag, dict) else [flag]
    if not all(isinstance(n, int) and not isinstance(n, bool) for n in vezes):
        raise ValueError("tem de ser o número de vezes, ou as vezes por limiar")
    return flag


def _celulas_da_serie(serie: Any) -> list[Any]:
    if isinstance(serie, list):
        return serie
    if not isinstance(serie, dict):
        raise ValueError("tem de ser série por hora ou lista")
    fora_da_folha = [str(hora) for hora in serie if hora_da_folha(hora) is None]
    if fora_da_folha:
        raise ValueError(f"com chave que não é hora da folha: {', '.join(fora_da_folha)}")
    celulas: list[Any] = []
    for leitura in serie.values():
        celulas += leitura if isinstance(leitura, list) else [leitura]
    return celulas


def _conferir_serie(serie: Any) -> Any:
    for celula in _celulas_da_serie(serie):
        _conferir_celula(celula)
    return serie


def _eh_agregado(serie: Any) -> bool:
    return isinstance(serie, dict) and bool(serie) and set(serie) <= CHAVES_DO_AGREGADO


def _conferir_serie_ou_agregado(serie: Any) -> Any:
    return serie if _eh_agregado(serie) else _conferir_serie(serie)


def _forma_do_vital(serie: Any) -> str:
    return "agregado" if isinstance(serie, AgregadoDoVital) or _eh_agregado(serie) else "serie"


def _conferir_vazao(vazao: Any) -> Any:
    conferir_numero = _na_faixa(0, 999)
    if not isinstance(vazao, dict | list):
        return conferir_numero(vazao)
    for celula in _celulas_da_serie(_conferir_serie(vazao)):
        if _numero_do_campo(celula) is not None:  # a célula ilegível fica fora da sequência, não é erro
            conferir_numero(celula)
    return vazao


def _nulo_vira_lista(valor: Any) -> Any:
    return [] if valor is None else valor


def _nulo_vira_dicionario(valor: Any) -> Any:
    return {} if valor is None else valor


def _conferir_lista_de_textos(valor: Any) -> Any:
    if valor is None:
        return []
    if not isinstance(valor, list) or not all(isinstance(texto, str) for texto in valor):
        raise ValueError("tem de ser lista de textos")
    return valor


def _separar_linhas(valor: Any) -> Any:
    return valor.split("\n") if isinstance(valor, str) else valor


def _conferir_linhas_da_prescricao(linhas: Any) -> Any:
    def certa(linha: Any) -> bool:
        if not isinstance(linha, list | tuple) or len(linha) != 2:
            return False
        rotulo, itens = linha
        return (
            isinstance(rotulo, str)
            and bool(rotulo.strip())
            and isinstance(itens, list)
            and all(isinstance(item, str) for item in itens)
        )

    if linhas is None:
        return []
    if not isinstance(linhas, list) or not all(certa(linha) for linha in linhas):
        raise ValueError('tem de ser [["RÓTULO", ["item", …]], …] (item único também vai numa lista)')
    return linhas


def _conferir_data_com_ano(texto: str) -> str:
    if not DATA_COM_ANO.fullmatch(texto):
        raise ValueError("tem de ser dd/mm/aaaa")
    return texto


# ── tipos dos campos ─────────────────────────────────────────────────────────

TextoObrigatorio = Annotated[str, Field(min_length=1)]
DataComAno = Annotated[TextoObrigatorio, AfterValidator(_conferir_data_com_ano)]
ListaDeTextos = Annotated[list[str], BeforeValidator(_conferir_lista_de_textos)]
LinhasDeTexto = Annotated[ListaDeTextos, BeforeValidator(_separar_linhas)]  # texto com quebras de linha também vale
LinhasDaPrescricao = Annotated[list[tuple[str, list[str]]], BeforeValidator(_conferir_linhas_da_prescricao)]

Celula = int | float | str
CelulaNaoNula = Annotated[Celula | None, BeforeValidator(_conferir_celula)]  # pode faltar, não pode ser nula
Serie = dict[str, Celula | list[Celula]] | list[Celula]
SerieDaFolha = Annotated[Serie, BeforeValidator(_conferir_serie)]

HorasDoBalanco = Annotated[float | None, BeforeValidator(_na_faixa(1, 24))]  # pode faltar, não pode ser nulo
PesoEmKg = Annotated[float | Literal["?"], BeforeValidator(_na_faixa_ou_ilegivel(30, 250))]
AlturaEmCm = Annotated[float, BeforeValidator(_na_faixa(120, 230))]
Ampolas = Annotated[float, BeforeValidator(_na_faixa(0.1, 50))]
VolumeEmMl = Annotated[float, BeforeValidator(_na_faixa(0, 1000))]
PorAmpola = Annotated[float, BeforeValidator(_maior_que_zero)]
Vazao = Annotated[float | Serie, BeforeValidator(_conferir_vazao)]

NomeDoVital = Literal["PAS", "PAD", "PAM", "FC", "FR", "SpO2", "TAX", "Dx"]


# ── modelos ──────────────────────────────────────────────────────────────────


class ModeloDoContrato(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AgregadoDoVital(ModeloDoContrato):
    """Só o máximo e o mínimo, quando a folha não dá a série."""

    max: CelulaNaoNula = None
    min: CelulaNaoNula = None
    flag: Annotated[int | dict[str, int], BeforeValidator(_conferir_flag)] | None = Field(
        default=None, description="vezes fora do limiar, ou vezes por limiar"
    )


Vital = Annotated[
    Annotated[AgregadoDoVital, Tag("agregado")] | Annotated[Serie, Tag("serie")],
    Discriminator(_forma_do_vital),
    BeforeValidator(_conferir_serie_ou_agregado),
]


class Meta(ModeloDoContrato):
    unidade: TextoObrigatorio = Field(description="ex.: UTI 2")
    data: DataComAno = Field(description="data do plantão, dd/mm/aaaa")
    turno: TextoObrigatorio = Field(description="diurno ou noturno")
    data_prescricao: TextoObrigatorio = Field(description="data da prescrição lida")
    janela: str | None = Field(default=None, description="janela pedida; sem ela, 24 h")
    recorte: str | None = Field(default=None, description="recorte de turno, só quando ele pedir")
    horas_balanco: HorasDoBalanco = Field(default=None, description="horas que o balanço cobre, se não forem 24")


class ItemDeBalanco(ModeloDoContrato):
    nome: str = Field(description="nome do ganho ou da perda, como na folha")
    serie: SerieDaFolha | None = Field(default=None, description="células por hora ou em lista")
    ml: Annotated[Celula, BeforeValidator(_conferir_celula)] | None = Field(
        default=None, description="total em ml, quando não há série"
    )

    @model_validator(mode="after")
    def _tem_volume(self) -> "ItemDeBalanco":
        if self.serie is None and self.ml is None:
            raise ValueError("sem serie nem ml")
        return self


class ConferenciaDaEnfermagem(ModeloDoContrato):
    """Rodapé da folha: só confere a soma das células."""

    ganhos: CelulaNaoNula = None
    perdas: CelulaNaoNula = None
    diurese: CelulaNaoNula = None
    bh: CelulaNaoNula = None


class InfusaoContinua(ModeloDoContrato):
    droga: str = Field(description="genérico, marca ou apelido")
    ampolas: Ampolas = Field(description="ampolas na bolsa")
    diluente_ml: VolumeEmMl | None = Field(default=None, description="diluente da prescrição, sem as ampolas")
    volume_final_ml: VolumeEmMl | None = Field(default=None, description="volume final da bolsa; 0 = puro")
    mg_por_ampola: PorAmpola | None = Field(default=None, description="só se diferente da tabela")
    ml_por_ampola: PorAmpola | None = Field(default=None, description="só se diferente da tabela")
    ml_h: Vazao | None = Field(default=None, description="vazão: número ou série; sem ela, a do balanço")

    @model_validator(mode="after")
    def _tem_uma_diluicao(self) -> "InfusaoContinua":
        if self.diluente_ml is None and self.volume_final_ml is None:
            raise ValueError("sem diluente_ml nem volume_final_ml")
        if self.diluente_ml is not None and self.volume_final_ml is not None:
            raise ValueError("com diluente_ml e volume_final_ml: use um dos dois")
        return self


class Ficha(ModeloDoContrato):
    """Bloco da ficha-cola. O cabeçalho só vem aqui quando o texto difere do leito."""

    infusoes: LinhasDaPrescricao = Field(description="ATB, VM, DIETA, TRS: [[rótulo, [itens]]]")
    sistemas: LinhasDaPrescricao = Field(description="prescrição inteira, por sistema: [[rótulo, [itens]]]")
    vigiar: ListaDeTextos = Field(description="pendências, 1 linha cada")
    lab: ListaDeTextos = Field(description="série de 72 h")
    exames: ListaDeTextos = Field(default=[], description="exame relevante em 1 linha")
    lab_titulo: str | None = None
    janela_controles: str | None = None
    janela_balanco: str | None = None
    alergia: str | None = None
    hd: str | None = None
    disp: str | None = None
    lado_direito: ListaDeTextos | None = Field(default=None, description="rótulos forçados na coluna 3")
    denso: bool | None = Field(default=None, strict=True, description="força menos ar entre as linhas")


class Leito(ModeloDoContrato):
    leito: TextoObrigatorio = Field(description="número do leito, em texto")
    nome: TextoObrigatorio
    iniciais: str | None = None
    idade_sexo: TextoObrigatorio = Field(description="ex.: 36F")
    dia_uti: str | None = Field(default=None, description="ex.: D4 UTI; pode sair de admissao_uti")
    admissao_uti: str | None = Field(default=None, description="dia da admissão na UTI = D1")
    dia_internacao: str | None = Field(default=None, description="dia de hospital, ex.: 5º")
    hd: str | None = Field(default=None, description="hipóteses diagnósticas")
    alergia: str | None = Field(default=None, description='"nega" se não houver, "?" se não souber')
    dispositivos: str | None = None
    dieta: str | None = None
    sup_o2: str | None = Field(default=None, description="AA, cateter ou VM com os parâmetros")
    evacuacao: str | None = None
    peso_kg: PesoEmKg | None = Field(default=None, description='30 a 250; "?" se ilegível')
    altura_cm: AlturaEmCm | None = Field(default=None, description="120 a 230")
    turno: str | None = Field(default=None, description="se diferente da meta")
    janela: str | None = Field(default=None, description="se diferente da meta")
    recorte: str | None = Field(default=None, description="se diferente da meta")
    horas_balanco: HorasDoBalanco = Field(default=None, description="se diferente da meta")

    vitais: Annotated[dict[NomeDoVital, Vital], BeforeValidator(_nulo_vira_dicionario)] = Field(
        default={}, description="por hora, em lista ou agregado"
    )
    ganhos: Annotated[list[ItemDeBalanco], BeforeValidator(_nulo_vira_lista)] = []
    perdas: Annotated[list[ItemDeBalanco], BeforeValidator(_nulo_vira_lista)] = []
    conferencia_enfermagem: ConferenciaDaEnfermagem | None = None
    outros_balanco: LinhasDeTexto = Field(default=[], description="linha livre do bloco; droga em bomba não vem aqui")
    infusoes_continuas: Annotated[list[InfusaoContinua], BeforeValidator(_nulo_vira_lista)] = []

    laboratorio: LinhasDeTexto = []
    terapias: LinhasDeTexto = []
    exame_fisico: LinhasDeTexto = []
    evolucao: LinhasDeTexto = Field(default=[], description="eventos das 24 h")
    impressao: LinhasDeTexto = []
    conduta: LinhasDeTexto = []
    plano_anterior: LinhasDeTexto = Field(default=[], description="plano da evolução anterior")
    alertas: ListaDeTextos = Field(default=[], description="só para o chat")
    avisos: ListaDeTextos = Field(default=[], description="só para o Conferir")
    prescricao_lida: dict[str, list[str]] | None = Field(default=None, description="prescrição lida, por bloco")

    ficha: Ficha

    @model_validator(mode="after")
    def _tem_cabecalho_e_dia_de_uti(self) -> "Leito":
        faltas = []
        if not self.dia_uti and not self.admissao_uti:
            faltas.append("falta dia_uti (ou admissao_uti)")
        if not self.alergia and not self.ficha.alergia:
            faltas.append('falta alergia (ou ficha.alergia): se não houver alergia, escreva "nega"; se não souber, "?"')
        if not self.hd and not self.ficha.hd:
            faltas.append("falta hd (ou ficha.hd)")
        if not self.dispositivos and not self.ficha.disp:
            faltas.append("falta dispositivos (ou ficha.disp)")
        if faltas:
            raise ValueError("\n".join(faltas))
        return self


class Plantao(ModeloDoContrato):
    meta: Meta
    leitos: Annotated[list[Leito], Field(min_length=1)]


# ── leitura e mensagens ──────────────────────────────────────────────────────


def ler_plantao(caminho: Path) -> Plantao:
    """Plantão do arquivo JSON. Fora do contrato, `ContratoInvalido` com todos os erros."""
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except json.JSONDecodeError as falha:
        raise ContratoInvalido(
            [f"o arquivo não é um JSON válido (linha {falha.lineno}, coluna {falha.colno})"]
        ) from None
    try:
        return Plantao.model_validate(dados)
    except ValidationError as recusa:
        # sem encadear: a mensagem do pydantic repete o valor recusado, que pode ser dado do paciente
        raise ContratoInvalido(_erros_em_portugues(recusa, dados)) from None


def erros_do_contrato(dados: dict[str, Any]) -> list[str]:
    """Mensagens em português ("leito 04: peso_kg fora da faixa 30-250"); lista vazia = contrato ok."""
    try:
        Plantao.model_validate(dados)
    except ValidationError as recusa:
        return _erros_em_portugues(recusa, dados)
    return []


def _erros_em_portugues(recusa: ValidationError, dados: Any) -> list[str]:
    erros = []
    for erro in recusa.errors(include_url=False):
        dono, campo = _onde(erro["loc"], dados)
        if campo == "leitos" and (erro["type"] == "missing" or not erro["input"]):
            erros.append("nenhum leito no JSON")
            continue
        erros += [f"{dono}{linha}" for linha in _motivo(erro, campo).splitlines()]
    return erros


def _onde(loc: tuple[int | str, ...], dados: Any) -> tuple[str, str]:
    """De quem é o erro ("leito 04: ", "meta: ") e o caminho do campo ("perdas[dreno].serie")."""
    dono, valor = "", dados
    if not loc:
        dono = "o plantão "
    elif len(loc) > 1 and loc[0] == "meta":
        dono, loc = "meta: ", loc[1:]
        valor = dados["meta"]
    elif len(loc) > 1 and loc[0] == "leitos":
        valor = dados["leitos"][loc[1]]
        numero = valor.get("leito") if isinstance(valor, dict) else None
        dono, loc = f"leito {numero or '?'}: ", loc[2:]
    campo = ""
    for parte in loc:
        if parte in ("agregado", "serie") and isinstance(valor, dict) and parte not in valor:
            continue  # forma do vital, não é campo do JSON
        if isinstance(parte, int):
            valor = valor[parte]
            nome = (valor.get("nome") or valor.get("droga")) if isinstance(valor, dict) else None
            campo += f"[{nome if isinstance(nome, str) and nome else parte + 1}]"
        elif parte != "[key]":
            valor = valor.get(parte) if isinstance(valor, dict) else None
            campo += f".{parte}" if campo else parte
    return dono, campo


def _motivo(erro: Any, campo: str) -> str:
    tipo = erro["type"]
    if tipo == "value_error":
        return f"{campo} {erro['ctx']['error']}".strip()
    if tipo in ("extra_forbidden", "literal_error"):
        return CAMPOS_APOSENTADOS.get(campo, f"campo desconhecido: {campo}")
    if tipo in ("missing", "string_too_short") or (campo and erro["input"] is None):
        return f"falta {campo}"
    if tipo == "string_type":
        return f"{campo} tem de ser texto"
    if tipo == "list_type":
        return f"{campo} tem de ser lista"
    if tipo in ("model_type", "dict_type"):
        return f"{campo} tem de ser um objeto com campos".strip()
    return f"{campo} com valor de tipo errado"
