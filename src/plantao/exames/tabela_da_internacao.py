"""Do painel de exames para a tabela da internação: que linha cada exame ocupa e que coluna cada coleta ocupa."""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, NamedTuple

from plantao.numeros_e_datas import ler_data, ler_numero

PO2_MAXIMA_DE_GASO_VENOSA = 60

HEMOGRAMA = "HEMOGRAMA"
GASOMETRIA = "GASOMETRIA"
COAGULACAO = "COAGULAÇÃO"
OUTROS = "OUTROS"
URINA = "URINA TIPO I"


class LinhaDaTabela(NamedTuple):
    grupo: str
    rotulo: str
    unidade: str = ""
    nomes_no_laudo: tuple[str, ...] = ()  # sigla do leitor de laudos ou nome do exame, só letras maiúsculas e números
    sempre_aparece: bool = False


class Coleta(NamedTuple):
    quando: datetime
    ordem: int = 0  # 1 em diante: outra amostra da mesma hora (gasometria arterial e venosa)


Valor = Decimal | str


BASTOES = LinhaDaTabela(HEMOGRAMA, "Bastões", "%", ("BAST", "BASTONETES"), True)
BASTOES_ABSOLUTOS = LinhaDaTabela(HEMOGRAMA, "Bastões", "/mm³", ("BASTONETESABS",), True)
SEGMENTADOS = LinhaDaTabela(HEMOGRAMA, "Segmentados", "%", ("SEG", "SEGMENTADOS"), True)
SEGMENTADOS_ABSOLUTOS = LinhaDaTabela(HEMOGRAMA, "Segmentados", "/mm³", ("SEGMENTADOSABS",), True)
NEUTROFILOS = LinhaDaTabela(HEMOGRAMA, "Neutrófilos", "%", ("NEUTROFILOS",), True)
NEUTROFILOS_ABSOLUTOS = LinhaDaTabela(HEMOGRAMA, "Neutrófilos", "/mm³", ("NEUTROFILOSABS",), True)
TIPO_DA_GASO = LinhaDaTabela(GASOMETRIA, "Tipo", sempre_aparece=True)
PO2 = LinhaDaTabela(GASOMETRIA, "pO2", "mmHg", ("PO2",), True)

LINHAS = (
    LinhaDaTabela(HEMOGRAMA, "Hb", "g/dL", ("HB", "HEMOGLOBINA"), True),
    LinhaDaTabela(HEMOGRAMA, "Ht", "%", ("HT", "HEMATOCRITO"), True),
    LinhaDaTabela(HEMOGRAMA, "Leucócitos", "/mm³", ("LEUCO", "LEUCOCITOS"), True),
    BASTOES,
    BASTOES_ABSOLUTOS,
    SEGMENTADOS,
    SEGMENTADOS_ABSOLUTOS,
    NEUTROFILOS,
    NEUTROFILOS_ABSOLUTOS,
    LinhaDaTabela(HEMOGRAMA, "Plaquetas", "/mm³", ("PLAQ", "PLAQUETAS"), True),
    TIPO_DA_GASO,
    LinhaDaTabela(GASOMETRIA, "pH", "", ("PH",), True),
    LinhaDaTabela(GASOMETRIA, "pCO2", "mmHg", ("PCO2",), True),
    PO2,
    LinhaDaTabela(GASOMETRIA, "HCO3", "mmol/L", ("HCO3",), True),
    LinhaDaTabela(GASOMETRIA, "BE", "mmol/L", ("BE",), True),
    LinhaDaTabela(GASOMETRIA, "SO2", "%", ("SATO2",), True),
    LinhaDaTabela(GASOMETRIA, "Lactato", "mmol/L", ("LACTATO",), True),
    LinhaDaTabela("FUNÇÃO RENAL", "Ureia", "mg/dL", ("UR", "UREIA"), True),
    LinhaDaTabela("FUNÇÃO RENAL", "Creatinina", "mg/dL", ("CR", "CREATININA"), True),
    LinhaDaTabela("ELETRÓLITOS", "Na", "mmol/L", ("NA", "SODIO"), True),
    LinhaDaTabela("ELETRÓLITOS", "K", "mmol/L", ("K", "POTASSIO"), True),
    LinhaDaTabela("ELETRÓLITOS", "Mg", "mg/dL", ("MG", "MAGNESIO"), True),
    LinhaDaTabela("ELETRÓLITOS", "Ca iônico", "mmol/L", ("CAI", "CALCIOIONICO"), True),
    LinhaDaTabela("ELETRÓLITOS", "Ca total", "mg/dL", ("CALCIO", "CALCIOTOTAL")),
    LinhaDaTabela("ELETRÓLITOS", "Fósforo", "mg/dL", ("P", "FOSFORO")),
    LinhaDaTabela("HEPATO", "TGO", "U/L", ("TGO", "AST", "TRANSAMINASEOXALACETICA", "TRANSAMINASEOXALACETICATGO")),
    LinhaDaTabela("HEPATO", "TGP", "U/L", ("TGP", "ALT", "TRANSAMINASEPIRUVICA", "TRANSAMINASEPIRUVICATGP")),
    LinhaDaTabela("HEPATO", "GGT", "U/L", ("GGT", "GAMAGT", "GAMAGLUTAMILTRANSFERASE")),
    LinhaDaTabela("HEPATO", "FA", "U/L", ("FA", "FOSFATASEALCALINA")),
    LinhaDaTabela("HEPATO", "BT", "mg/dL", ("BT", "BILIRRUBINATOTAL", "BILIRRUBINASTOTAL")),
    LinhaDaTabela("HEPATO", "BD", "mg/dL", ("BD", "BILIRRUBINADIRETA", "BILIRRUBINASDIRETA")),
    LinhaDaTabela("HEPATO", "BI", "mg/dL", ("BI", "BILIRRUBINAINDIRETA", "BILIRRUBINASINDIRETA")),
    LinhaDaTabela("HEPATO", "Albumina", "g/dL", ("ALBUMINA",)),
    LinhaDaTabela("HEPATO", "Proteínas totais", "g/dL", ("PROTEINASTOTAIS",)),
    LinhaDaTabela("HEPATO", "Globulina", "g/dL", ("GLOBULINA", "GLOBULINAS")),
    LinhaDaTabela("HEPATO", "Relação A/G", "", ("RELACAOAG",)),
    LinhaDaTabela(COAGULACAO, "INR", "", ("INR",), True),
    LinhaDaTabela(COAGULACAO, "TP", "s", ("TEMPODEPROTROMBINA", "TEMPODEPROTROMBINATAP"), True),
    LinhaDaTabela(COAGULACAO, "TTPA", "s", ("TTPA", "TEMPOATIVTROMPARCIALA1"), True),
    LinhaDaTabela(COAGULACAO, "Ativ. protromb.", "%", ("ATIVIDADEDEPROTROMBINA", "ATIVIDADEDAPROTROMBINA")),
    LinhaDaTabela(COAGULACAO, "D-dímero", "µg/mL", ("DDIMERO", "DIMERO")),
    LinhaDaTabela("INFLAMATÓRIOS", "PCR", "mg/L", ("PCR", "PROTEINACREATIVA"), True),
    LinhaDaTabela("INFLAMATÓRIOS", "VHS", "mm/h", ("VHS", "VELOCIDADEDEHEMOSSEDIMENTACAO")),
    LinhaDaTabela("MARCADORES CARDÍACOS", "Troponina", "ng/mL", ("TROPONINA",)),
    LinhaDaTabela("MARCADORES CARDÍACOS", "CK-MB", "ng/mL", ("CKMB",)),
    LinhaDaTabela("MARCADORES CARDÍACOS", "CPK", "U/L", ("CPK", "CREATINOFOSFOQUINASE", "CREATINOFOSFOQUINASECPK")),
    LinhaDaTabela(OUTROS, "Amilase", "U/L", ("AMILASE",)),
    LinhaDaTabela(OUTROS, "Ferritina", "ng/mL", ("FERRITINA",)),
    LinhaDaTabela(OUTROS, "Ferro", "mcg/dL", ("FERRO", "FERROSERICO")),
    LinhaDaTabela(OUTROS, "Glicose", "mg/dL", ("GLICOSE",)),
    LinhaDaTabela(OUTROS, "LDH", "U/L", ("LDH", "DESIDROGENASELATICA")),
    LinhaDaTabela(OUTROS, "Lipase", "U/L", ("LIPASE",)),
    LinhaDaTabela(OUTROS, "Reticulócitos", "%", ("RETICULOCITOS",)),
    LinhaDaTabela(OUTROS, "Vitamina B12", "pg/mL", ("VITAMINAB12",)),
)
LINHA_DO_NOME = {nome: linha for linha in LINHAS for nome in linha.nomes_no_laudo}

# Começo do título do bloco -> grupo da tabela. Destes blocos só entram os itens das LINHAS do próprio grupo.
GRUPO_DO_BLOCO = {"HEMOGRAMA": HEMOGRAMA, "GASOMETRIA": GASOMETRIA, "TEMPODE": COAGULACAO}
# Outros blocos de sangue com vários itens. Item de bloco desconhecido (líquor, por exemplo) não vira linha de sangue.
OUTROS_BLOCOS_DE_SANGUE = ("BILIRRUBINA", "PROTEINASTOTAIS", "PAINELCARDIACO")
BLOCOS_DE_URINA = ("URINATIPO", "URINALISE", "EXAMEDEURINA", "SUMARIODEURINA", "EAS")
PRIMEIROS_DA_URINA = ("LEUCOCITOS", "HEMACIAS", "NITRITOS", "BACTERIAS", "PROTEINAS", "CILINDROS", "DENSIDADE")

UNIDADE_ESCRITA = {"/mm3": "/mm³", "seg.": "s", "seg": "s"}
NOME_COM_BLOCO = re.compile(r"(.+) \((.+)\)")
RESULTADO_COM_COLETA = re.compile(r"(.*?) \((\d\d/\d\d) (\d\d):(\d\d)\)(?: \| |$)")
NUMERO = re.compile(r"-?\d[\d.,]*")


def so_letras_e_numeros(texto: str) -> str:
    """Nome do exame sem acento, em maiúsculas, como o `chave` do ler_laudo.js."""
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c))
    return re.sub(r"[^A-Z0-9]", "", sem_acento.upper())


def linha_do_exame(nome: str, sigla: str = "") -> LinhaDaTabela | None:
    """Linha do exame do painel ("Hemoglobina (HEMOGRAMA)"); None para item de bloco que a tabela não mostra."""
    partes = NOME_COM_BLOCO.fullmatch(nome)
    item, bloco = (partes[1], so_letras_e_numeros(partes[2])) if partes else (nome, "")
    if bloco.startswith(BLOCOS_DE_URINA):
        return LinhaDaTabela(URINA, item)
    for comeco, grupo in GRUPO_DO_BLOCO.items():
        if bloco.startswith(comeco):
            linha = _linha_da_tabela(sigla, item)
            return linha if linha and linha.grupo == grupo else None
    nomes = [sigla, nome]
    if bloco.startswith(OUTROS_BLOCOS_DE_SANGUE):
        nomes += [bloco + item, item]
    return _linha_da_tabela(*nomes) or LinhaDaTabela(OUTROS, nome)


def _linha_da_tabela(*nomes: str) -> LinhaDaTabela | None:
    return next((LINHA_DO_NOME[chave] for nome in nomes if (chave := so_letras_e_numeros(nome)) in LINHA_DO_NOME), None)


class TabelaDaInternacao:
    """Exames de um paciente: `valores[linha][coleta]`, com as colunas em `coletas`."""

    def __init__(self, exames: Iterable[Mapping[str, Any]], referencia: date) -> None:
        self.valores: dict[LinhaDaTabela, dict[Coleta, Valor]] = {}
        self._resultados: dict[LinhaDaTabela, dict[Coleta, str]] = {}
        self._unidades: dict[LinhaDaTabela, str] = {}
        self.fora: list[str] = []
        for exame in exames:
            linha = linha_do_exame(exame["nome"], exame.get("sigla") or "")
            if linha is None:
                self.fora.append(exame["nome"])
                continue
            self._guardar_unidade(linha, exame.get("unidade") or "")
            for resultado, quando in resultados_da_serie(exame["serie"], referencia):
                self._guardar(linha, quando, resultado)
        for linha, por_coleta in self._resultados.items():
            ponto_e_milhar = so_letras_e_numeros(linha.rotulo) != "DENSIDADE"
            self.valores[linha] = {c: numero_ou_texto(r, ponto_e_milhar) for c, r in por_coleta.items()}
        self._somar_neutrofilos()
        self._classificar_gasometrias()
        self.coletas = sorted({coleta for por_coleta in self.valores.values() for coleta in por_coleta})

    def _guardar_unidade(self, linha: LinhaDaTabela, do_laudo: str) -> None:
        if do_laudo and not self._unidades.get(linha):
            self._unidades[linha] = UNIDADE_ESCRITA.get(do_laudo, do_laudo)

    def _guardar(self, linha: LinhaDaTabela, quando: datetime, resultado: str) -> None:
        na_linha = self._resultados.setdefault(linha, {})
        coleta = Coleta(quando)
        if linha.grupo == URINA and coleta in na_linha:  # tira química e sedimento têm itens de mesmo nome
            na_linha[coleta] += f" / {resultado}"
            return
        while coleta in na_linha:
            if linha.grupo != GASOMETRIA and na_linha[coleta] == resultado:
                return
            coleta = coleta._replace(ordem=coleta.ordem + 1)
        na_linha[coleta] = resultado

    def _somar_neutrofilos(self) -> None:
        for total, bastoes, segmentados in (
            (NEUTROFILOS, BASTOES, SEGMENTADOS),
            (NEUTROFILOS_ABSOLUTOS, BASTOES_ABSOLUTOS, SEGMENTADOS_ABSOLUTOS),
        ):
            for coleta, parcela in self.valores.get(bastoes, {}).items():
                outra = self.valores.get(segmentados, {}).get(coleta)
                if isinstance(parcela, Decimal) and isinstance(outra, Decimal):
                    self.valores.setdefault(total, {}).setdefault(coleta, parcela + outra)

    def _classificar_gasometrias(self) -> None:
        """A (arterial) ou V (venosa) pela pO2."""
        for coleta, po2 in self.valores.get(PO2, {}).items():
            if isinstance(po2, Decimal):
                tipo = "A" if po2 > PO2_MAXIMA_DE_GASO_VENOSA else "V"
                self.valores.setdefault(TIPO_DA_GASO, {})[coleta] = tipo

    def linhas(self) -> list[LinhaDaTabela]:
        """As fixas e as que têm valor, na ordem da planilha; exame fora da lista vai em ordem alfabética no grupo."""
        conhecidas = [
            linha for linha in LINHAS if linha.grupo != OUTROS and (linha.sempre_aparece or linha in self.valores)
        ]
        outros = sorted((linha for linha in self.valores if linha.grupo == OUTROS), key=lambda linha: linha.rotulo)
        urina = sorted((linha for linha in self.valores if linha.grupo == URINA), key=_ordem_na_urina)
        return conhecidas + outros + urina

    def unidade(self, linha: LinhaDaTabela) -> str:
        return self._unidades.get(linha) or linha.unidade

    def tem_resultado(self, nome_do_pedido: str, quando: datetime) -> bool:
        """O pedido pendente já tem valor nesta coleta?"""
        pedido = so_letras_e_numeros(nome_do_pedido)
        if pedido.startswith(BLOCOS_DE_URINA):
            procuradas = [linha for linha in self.valores if linha.grupo == URINA]
        elif pedido.startswith((HEMOGRAMA, GASOMETRIA)):
            procuradas = [linha for linha in self.valores if pedido.startswith(linha.grupo)]
        else:
            linha_do_pedido = linha_do_exame(nome_do_pedido)
            procuradas = [linha_do_pedido] if linha_do_pedido else []
        return any(Coleta(quando) in self.valores.get(linha, {}) for linha in procuradas)


def _ordem_na_urina(linha: LinhaDaTabela) -> tuple[int, str]:
    chave = so_letras_e_numeros(linha.rotulo)
    posicao = PRIMEIROS_DA_URINA.index(chave) if chave in PRIMEIROS_DA_URINA else len(PRIMEIROS_DA_URINA)
    return posicao, linha.rotulo


def resultados_da_serie(serie: str, referencia: date) -> list[tuple[str, datetime]]:
    """Série do painel, "35,0 (31/12 23:50) | 41,5 (02/01 00:10)", em pares (resultado, hora da coleta)."""
    return [
        (achado[1], hora_da_coleta(f"{achado[2]} {achado[3]}:{achado[4]}", referencia))
        for achado in RESULTADO_COM_COLETA.finditer(serie)
    ]


def hora_da_coleta(texto: str, referencia: date) -> datetime:
    """Coleta "dd/mm hh:mm" do painel, no ano mais recente que não passa da referência."""
    dia = ler_data(texto, referencia)
    if dia is None:
        raise ValueError(f"coleta sem data válida no painel: {texto!r}")
    return datetime.combine(dia, time.fromisoformat(texto[-5:]))


def numero_ou_texto(resultado: str, ponto_e_milhar: bool) -> Valor:
    """Número quando o resultado é só um número; "< 0,01" e "Negativo" ficam como no laudo."""
    numero = ler_numero(resultado, ponto_e_milhar=ponto_e_milhar) if NUMERO.fullmatch(resultado.strip()) else None
    return resultado if numero is None else numero
