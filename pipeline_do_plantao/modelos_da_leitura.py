"""Formulário da leitura: um modelo Pydantic por arquivo de `<plantao>/leitura/`, e as tabelas que o pipeline grava.

O texto entre aspas embaixo de cada campo vai para o JSON Schema (`plantao formulario`): é a instrução de quem lê.
"""
from datetime import date, datetime
from typing import Annotated, ClassVar, Literal, Self

from dlt.common.libs.pydantic import DltConfig
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator
from pydantic.fields import FieldInfo
from pydantic.json_schema import SkipJsonSchema
from pydantic_core import PydanticCustomError


def _data_que_existe(texto: str) -> str:
    """O padrão deixa passar 31/11; sem isto o erro só aparece no banco, sem leito nem campo."""
    try:
        datetime.fromisoformat(texto)
    except ValueError:
        raise PydanticCustomError("data_que_nao_existe", "data que não existe no calendário") from None
    return texto


NumeroLido = Annotated[str, Field(
    pattern=r"^(\?|[<>]?\d{1,6}(,\d{1,3})?)$",
    description="Número como está na fonte, com vírgula decimal, sem ponto de milhar e sem sinal; '?' se ilegível.")]
SaldoLido = Annotated[str, Field(
    pattern=r"^(\?|-?\d{1,6}(,\d{1,3})?)$",
    description="Como os outros números, mas aceita '-' na frente.")]
NumeroDaAdmissao = Annotated[str, Field(
    pattern=r"^[<>≥≤]? ?-?\d{1,6}(,\d{1,3})?$",
    description="Número da admissão como escrito ('≥ 38' vale). Ilegível fica nulo e vai para itens_para_conferir.")]
Leito = Annotated[str, Field(pattern=r"^\d{2}$", description="Leito de saída, o da evolução, com 2 dígitos.")]
Hora = Annotated[int, Field(ge=0, le=23, description="Hora da coluna da folha; 24 vira 0.")]
Minuto = Annotated[int, Field(ge=0, le=59, description="30 na aferição das 13:30; vazio na hora cheia.")]
DataHora = Annotated[str, Field(
    pattern=r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])( ([01]\d|2[0-3]):[0-5]\d)?$",
    description="'AAAA-MM-DD HH:MM', ou 'AAAA-MM-DD' quando o laudo não traz a hora."), AfterValidator(_data_que_existe)]
DataComHora = Annotated[str, Field(
    pattern=r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01]) ([01]\d|2[0-3]):[0-5]\d$",
    description="'AAAA-MM-DD HH:MM'."), AfterValidator(_data_que_existe)]
Identificacao = Annotated[str, Field(
    pattern=r"^\d+$", description="Só os algarismos, como na etiqueta. Ilegível fica nulo: o número liga os plantões.")]
Fonte = Literal["folha_de_controle", "prescricao", "admissao", "evolucao_anterior", "laudo", "anotacao", "ditado",
                "entrega"]


# dlt: campo novo vira coluna no banco que já existe, desde que seja opcional (`| None`), porque as linhas antigas não o têm.
# O campo que o modelo não tem continua recusado.
O_MODELO_MANDA_NA_TABELA: DltConfig = {"is_authoritative_model": True}


class LinhaDaLeitura(BaseModel):
    model_config = ConfigDict(extra="forbid", use_attribute_docstrings=True)
    dlt_config: ClassVar[DltConfig] = O_MODELO_MANDA_NA_TABELA

    chave_plantao: SkipJsonSchema[str] = ""
    fonte: Fonte | None = None
    """De onde a linha foi lida."""
    pagina: int | None = None
    """Página do arquivo de origem."""


class LinhaDoLeito(LinhaDaLeitura):
    leito: Leito


class Plantao(LinhaDaLeitura):
    """O plantão: uma linha só."""

    unidade: int
    data: date
    turno: Literal["diurno", "noturno"]
    data_da_prescricao: date
    exames_ate: DataComHora
    """Corte dos exames nos Word: coleta depois disto só sai na planilha."""
    janela_pedida: Literal["24h", "diurno", "noturno"] = "24h"
    consulta_de_exames_em: DataHora | None = None

    @property
    def chave(self) -> str:
        return f"{self.data}-uti{self.unidade}-{self.turno}"


class ArquivoDaEntrada(LinhaDaLeitura):
    """O que é cada arquivo de `inputs/`. As páginas não são escritas aqui: o pipeline conta."""

    arquivo: str
    """Nome do arquivo em `inputs/`."""
    tipo: Literal["controles", "prescricao", "laudo", "evolucao_anterior", "admissao", "anotacao", "copia"]


class Paciente(LinhaDoLeito):
    numero_de_atendimento: Identificacao | None = None
    prontuario: Identificacao | None = None
    nome: str
    idade_anos: int | None = None
    sexo: Literal["M", "F"] | None = None
    internado_em: date | None = None
    admitido_na_uti_em: date | None = None
    peso_kg: NumeroLido | None = None
    altura_cm: NumeroLido | None = None
    suporte_de_o2: str | None = None
    tipo_de_suporte: Literal["ar_ambiente", "cateter", "mascara", "cnaf", "vni", "vm"] | None = None
    """BiPAP, CPAP e uso intermitente são 'vni'."""
    dieta: str | None = None
    evacuacao: str | None = None
    """Texto da folha, como '++P'."""
    folha_escaneada_em: DataComHora | None = None
    """Hora em que a folha de controle deste leito foi escaneada, em hora de Brasília: a do arquivo no OneDrive. O banco
    deixa fora o volume anotado para depois dela."""
    leito_na_folha: str | None = None
    leito_na_prescricao: str | None = None
    leito_na_evolucao_anterior: str | None = None
    justificativa_sem_tev: str | None = None
    exames_a_mais_na_evolucao: list[str] = []
    documentos: list[Literal["evolucao", "ficha", "admissao"]] = ["evolucao", "ficha"]


class SituacaoDaAlergia(LinhaDoLeito):
    """Uma linha por leito e por fonte que tem o campo de alergia."""

    fonte: Fonte
    situacao: Literal["nega", "tem", "sem_registro"]
    """Campo vazio ou ilegível é 'sem_registro'; 'nega' só quando a fonte diz."""


class Alergia(LinhaDoLeito):
    fonte: Fonte
    como_escrita: str
    farmacos: list[str]
    """Genérico, pelo código da tabela de fármacos; vazio se não for remédio."""
    classes: list[str]
    """Classe, pelo código da tabela de fármacos; vazio se não for remédio."""


class SinalVital(LinhaDoLeito):
    """Uma linha por leito e por horário escrito na folha. Hora em branco não vira linha."""

    hora: Hora
    minuto: Minuto | None = None
    pas: NumeroLido | None = None
    pad: NumeroLido | None = None
    pam: NumeroLido | None = None
    fc: NumeroLido | None = None
    fr: NumeroLido | None = None
    spo2: NumeroLido | None = None
    tax: NumeroLido | None = None
    dx: NumeroLido | None = None
    """Glicemia capilar."""


class CelulaDoBalanco(LinhaDoLeito):
    """Uma linha por célula preenchida, também a anotada para depois do escaneamento. Texto como 'jejum' ou '-' não vira
    linha; '++P' vai para `evacuacao`.

    Coluna de perda que só tem '-' no período inteiro: cada '-' vira uma célula '0'. A de evacuação não: só '-' ou em branco
    é `evacuacao` 'ausente', e célula dela só com volume em ml.
    """

    lado: Literal["ganho", "perda"]
    item: str
    """Como escrito na coluna da folha."""
    hora: Hora
    valor_ml: NumeroLido


class RodapeDoBalanco(LinhaDoLeito):
    """Totais escritos no rodapé da folha; só conferem a soma das células."""

    ganhos_ml: NumeroLido | None = None
    perdas_ml: NumeroLido | None = None
    diurese_ml: NumeroLido | None = None
    bh_ml: SaldoLido | None = None


class LinhaExtraDoBalanco(LinhaDoLeito):
    """Dado do balanço que não é célula da folha e não entra na conta, como a UF programada da diálise."""

    ordem: int
    rotulo: str
    texto: str


class BombaDeInfusao(LinhaDoLeito):
    """Diluição prescrita. Preencher um só: `diluente_ml` ou `volume_final_ml` ('0' = droga pura)."""

    droga: str
    nome_na_prescricao: str
    ampolas: NumeroLido
    miligramas_por_ampola: NumeroLido | None = None
    mililitros_por_ampola: NumeroLido | None = None
    diluente_ml: NumeroLido | None = None
    volume_final_ml: NumeroLido | None = None

    @model_validator(mode="after")
    def um_so_volume(self) -> Self:
        if (self.diluente_ml is None) == (self.volume_final_ml is None):
            raise ValueError("preencha um só: diluente_ml ou volume_final_ml")
        return self


class VazaoDaBomba(LinhaDoLeito):
    droga: str
    coluna: str | None = None
    """Só quando a droga tem mais de uma coluna na folha: como escrita em cada uma ('Nora 2'), ou '1' e '2'."""
    hora: Hora
    ml_por_hora: NumeroLido


class ItemDaPrescricao(LinhaDoLeito):
    """Um item da prescrição por linha, inclusive pele, tópicos e sintomáticos."""

    ordem: int
    rotulo: str
    """Código da tabela de rótulos da prescrição (dva, atb, neuro, cv…)."""
    nome: str
    """Sai em negrito."""
    complemento: str | None = None
    farmacos: list[str] = []
    """Genéricos, pelo código da tabela de fármacos."""
    situacao: Literal["em_uso", "se_necessario", "acm", "suspenso"]
    tipo: Literal["medicamento", "dieta", "agua_pela_sonda", "suporte_ventilatorio", "dialise",
                  "afericao_de_glicemia", "correcao_de_glicemia", "profilaxia_mecanica", "heparina_de_selo", "cuidado"]
    dieta_por_sonda: bool = False
    inicio_do_antibiotico: date | None = None
    dia_final_do_antibiotico: int | None = None
    """Só com situação 'suspenso': o D que a fonte traz, copiado."""


class SuspensaoDoPlanoAnterior(LinhaDoLeito):
    """Só ordem incondicional de suspender."""

    farmaco: str
    trecho: str


class ExameDeLaboratorio(LinhaDoLeito):
    """Uma linha por coleta e por analito."""

    coletado_em: DataHora
    liberado_em: DataHora | None = None
    analito: str
    """Código da tabela de analitos."""
    nome_no_laudo: str | None = None
    valor: str
    unidade: str | None = None
    amostra: int = 1
    """2 quando há duas amostras no mesmo horário."""
    identificador_do_laudo: str | None = None
    amostra_da_maquina_de_dialise: bool = False


class Cultura(LinhaDoLeito):
    coletado_em: DataHora
    liberado_em: DataHora | None = None
    exame: str
    resultado: str
    identificador_do_laudo: str | None = None


class ExamePendente(LinhaDoLeito):
    solicitado_em: DataHora
    exames: str
    identificador_do_laudo: str | None = None


class LaudoLido(LinhaDaLeitura):
    """Uma linha por laudo aberto, inclusive o que só tem cultura ou pendência."""

    identificador_do_laudo: str
    """Id do site ou, em PDF solto, o nome do arquivo sem extensão."""
    incluido_em: str | None = None
    """Copiado de `inputs/laudos/laudos.json`."""
    pendente: bool | None = None
    """Copiado de `inputs/laudos/laudos.json`."""


class TextoDaEvolucao(LinhaDoLeito):
    """Uma ordem do plano por linha."""

    secao: Literal["exame_fisico", "eventos", "impressao", "plano"]
    numero_do_tema: int | None = None
    tema: str | None = None
    """Nulo quando o item do plano é uma frase só, sem 'Tema:'."""
    ordem: int
    texto: str
    """Antibiótico em uso: '(I: dd/mm/aaaa)', sem D. Suspenso: '(D7 final, I: dd/mm/aaaa)', com o D da fonte."""


class ItemDoQuadro(LinhaDoLeito):
    quadro: Literal["hipotese", "dispositivo", "pendencia", "exame_de_imagem"]
    ordem: int
    texto: str
    """Antibiótico escrito como em `textos_da_evolucao`."""


class ItemParaConferir(LinhaDoLeito):
    ordem: int
    texto: str


class AlertaDoPlantao(LinhaDoLeito):
    """Alerta clínico que o leitor vê no material: até 3 por leito."""

    ordem: int
    texto: str
    """Frase curta, sem 'ALERTA:' na frente."""


class Admissao(LinhaDoLeito):
    descritor: str | None = None
    reinternacao: bool = False
    chegada: str | None = None
    historia: str | None = None
    antecedentes: str | None = None
    medicamentos_de_uso_domiciliar: str | None = None
    alergias: str | None = None
    iot: str | None = None
    cvc: str | None = None
    cateter_arterial: str | None = None
    svd: str | None = None
    sne_sng: str | None = None
    powerpicc: str | None = None
    outros_dispositivos: str | None = None
    drogas_vasoativas: str | None = None
    sedacao: str | None = None
    antibioticos: str | None = None
    npt: str | None = None
    tne: str | None = None
    pas: NumeroDaAdmissao | None = None
    pad: NumeroDaAdmissao | None = None
    pam: NumeroDaAdmissao | None = None
    fc: NumeroDaAdmissao | None = None
    spo2: NumeroDaAdmissao | None = None
    fr: NumeroDaAdmissao | None = None
    dx: NumeroDaAdmissao | None = None
    temperatura: NumeroDaAdmissao | None = None
    suporte_de_o2: str | None = None
    exame_geral: str | None = None
    exame_neurologico: str | None = None
    exame_cardiovascular: str | None = None
    exame_respiratorio: str | None = None
    exame_digestorio: str | None = None
    exame_das_extremidades: str | None = None


class TextoDaAdmissao(LinhaDoLeito):
    parte: Literal["problema", "subproblema", "exame", "subexame", "plano"]
    numero_do_tema: int | None = None
    tema: str | None = None
    ordem: int
    texto: str | None = None
    """Nulo só no plano, quando o tema é a frase inteira."""
    na_linha_do_tema: bool = False
    """Verdadeiro: texto na mesma linha do tema. Falso: item '- …', mesmo que seja um só."""


ARQUIVOS_DA_LEITURA: dict[str, type[BaseModel]] = {
    "plantao": Plantao,
    "arquivos_da_entrada": ArquivoDaEntrada,
    "pacientes": Paciente,
    "situacoes_da_alergia": SituacaoDaAlergia,
    "alergias": Alergia,
    "sinais_vitais": SinalVital,
    "balanco_celulas": CelulaDoBalanco,
    "rodape_do_balanco": RodapeDoBalanco,
    "linhas_extras_do_balanco": LinhaExtraDoBalanco,
    "bombas_de_infusao": BombaDeInfusao,
    "vazoes_das_bombas": VazaoDaBomba,
    "prescricao": ItemDaPrescricao,
    "suspensoes_do_plano_anterior": SuspensaoDoPlanoAnterior,
    "exames_de_laboratorio": ExameDeLaboratorio,
    "culturas": Cultura,
    "exames_pendentes": ExamePendente,
    "laudos_lidos": LaudoLido,
    "textos_da_evolucao": TextoDaEvolucao,
    "quadros_da_ficha": ItemDoQuadro,
    "itens_para_conferir": ItemParaConferir,
    "alertas_do_plantao": AlertaDoPlantao,
    "admissoes": Admissao,
    "textos_da_admissao": TextoDaAdmissao,
}
# folha de controle e laudo escaneado transcritos de novo, às cegas: o mesmo formulário, em tabelas próprias do banco, que
# as compara
PASTA_DA_SEGUNDA_LEITURA = "segunda-leitura"
PREFIXO_DA_SEGUNDA_LEITURA = "segunda_leitura_"
ARQUIVOS_DA_SEGUNDA_LEITURA: dict[str, type[BaseModel]] = {
    PREFIXO_DA_SEGUNDA_LEITURA + nome: ARQUIVOS_DA_LEITURA[nome]
    for nome in ("sinais_vitais", "balanco_celulas", "rodape_do_balanco", "vazoes_das_bombas",
                 "exames_de_laboratorio", "culturas", "exames_pendentes")}
QUANTAS_LINHAS: dict[str, FieldInfo] = {
    "plantao": Field(min_length=1, max_length=1),
    "pacientes": Field(min_length=1),
    "sinais_vitais": Field(min_length=1),
}


class LinhaDoPipeline(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dlt_config: ClassVar[DltConfig] = O_MODELO_MANDA_NA_TABELA

    chave_plantao: str = ""


class ArquivoDeEntrada(LinhaDoPipeline):
    arquivo: str
    paginas: int | None = None


class ArquivoNaPastaDeSaida(LinhaDoPipeline):
    arquivo: str


class TextoDoLaudo(LinhaDoPipeline):
    identificador_do_laudo: str
    pagina: int
    texto: str


class DocumentoGerado(LinhaDoPipeline):
    documento: str
    leito: str | None = None
    versao: int
    arquivo: str
    gerado_em: datetime


class FormatoDoDocumento(LinhaDoPipeline):
    documento: str
    arquivo: str
    elemento: Literal["estilo_normal", "trecho", "fundo", "fio"]
    fonte: str | None = None
    tamanho_em_pontos: float | None = None
    cor: str | None = None
    quantidade: int


class FolhasDaFicha(LinhaDoPipeline):
    arquivo: str
    leito: str
    variante: int
    folhas: int
    coube_com_folga: bool


class TextoEntregue(LinhaDoPipeline):
    versao: int
    tipo: Literal["alerta", "evolucao"]
    leito: str | None = None
    secao: str | None = None
    texto: str


TABELAS_DO_PIPELINE: dict[str, type[BaseModel]] = {
    "arquivos_de_entrada": ArquivoDeEntrada,
    "arquivos_na_pasta_de_saida": ArquivoNaPastaDeSaida,
    "textos_dos_laudos": TextoDoLaudo,
    "documentos_gerados": DocumentoGerado,
    "formato_dos_documentos": FormatoDoDocumento,
    "folhas_da_ficha": FolhasDaFicha,
    "textos_entregues": TextoEntregue,
}
