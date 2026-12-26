"""Drogas em bomba de infusão contínua: concentração, dose, teto e o texto da linha.

A dose sai da diluição prescrita (ampolas + diluente), nunca de uma diluição padrão suposta.

- linha_da_bomba(infusao, peso_kg, ganhos): recebe a InfusaoContinua, o peso (ou None) e os ItemDeBalanco dos ganhos;
  devolve LinhaDaBomba (grupo, texto da evolução, texto da ficha, doses, avisos) ou None se a droga não está na tabela.
- achar(nome): DrogaEmBomba pelo genérico, marca ou abreviação (o texto inteiro), ou None.
- drogas_mencionadas(texto): as DrogaEmBomba citadas num texto, na ordem da tabela.
- volume_final(droga, infusao) em ml; concentracao(droga, infusao) e dose(droga, concentracao, ml_h, peso_kg), nas
  unidades da tabela; dose por kg sem peso é None.
- vazoes(ml_h): (vazões na ordem da folha, só onde mudam; avisos).
- TABELA e GRUPOS: as drogas e a ordem das linhas na ficha.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from plantao.clinica.celulas_da_folha import arredondar, celulas_da_serie, ler_medida
from plantao.contrato_do_plantao import InfusaoContinua, ItemDeBalanco, Serie
from plantao.numeros_e_datas import ORDEM_DAS_HORAS_DA_FOLHA, escrever_numero, hora_da_folha
from plantao.texto_sem_acento import sem_acento

GRUPOS = ("DVA", "SEDAÇÃO", "BNM")


@dataclass(frozen=True)
class LimiteAntesDoTeto:
    acima_de: float
    motivo: str
    alerta: bool  # True sai como "ALERTA:"; False, como aviso simples


@dataclass(frozen=True)
class DrogaEmBomba:
    nome: str
    grupo: str
    massa_por_ampola: float  # mg; vasopressina em UI
    ml_por_ampola: float
    unidade_da_concentracao: str
    unidade_da_dose: str
    teto: float | None = None
    fonte_do_teto: str = ""
    marcas: tuple[str, ...] = ()  # a ficha leva a marca da prescrição
    abreviacoes: tuple[str, ...] = ()  # sinônimo e abreviação saem pelo genérico
    antes_do_teto: LimiteAntesDoTeto | None = None

    @property
    def identificador(self) -> str:
        return sem_acento(self.nome)

    @property
    def nomes(self) -> tuple[str, ...]:
        return (self.identificador, *self.marcas, *self.abreviacoes)

    @property
    def por_kg(self) -> bool:
        return "/kg/" in self.unidade_da_dose

    @property
    def casas_da_dose(self) -> int:
        if self.unidade_da_dose == "UI/min":
            return 3
        return 2 if self.por_kg else 1


# Apresentação, unidade, teto e fonte do teto são os do app calculadoras-uti (docs/index.html, `const DROGAS`): mudou
# no app, muda aqui.
TABELA = (
    DrogaEmBomba("Noradrenalina", "DVA", 4, 4, "mcg/ml", "mcg/kg/min", 1, "definido por você",
                 marcas=("hyponor",), abreviacoes=("norepinefrina", "nora")),
    DrogaEmBomba("Vasopressina", "DVA", 20, 1, "UI/ml", "UI/min", 0.07, "bula", marcas=("encrise",),
                 antes_do_teto=LimiteAntesDoTeto(0.04, "acima de 0,04 UI/min é terapia de resgate", alerta=False)),
    DrogaEmBomba("Adrenalina", "DVA", 1, 1, "mcg/ml", "mcg/kg/min", 2, "planilha e bula",
                 abreviacoes=("epinefrina",)),
    DrogaEmBomba("Dobutamina", "DVA", 250, 20, "mcg/ml", "mcg/kg/min", 20, "planilha",
                 marcas=("dobutrex",), abreviacoes=("dobuta",)),
    DrogaEmBomba("Milrinone", "DVA", 10, 10, "mcg/ml", "mcg/kg/min", 0.785, "planilha, 1,13 mg/kg/dia",
                 marcas=("primacor",), abreviacoes=("milrinona",)),
    DrogaEmBomba("Nitroprussiato", "DVA", 50, 2, "mcg/ml", "mcg/kg/min", 10, "planilha e bula", marcas=("nipride",),
                 antes_do_teto=LimiteAntesDoTeto(2, "acima de 2 mcg/kg/min o cianeto passa da depuração", alerta=True)),
    DrogaEmBomba("Nitroglicerina", "DVA", 50, 10, "mcg/ml", "mcg/min", 200, "planilha", marcas=("tridil",)),
    DrogaEmBomba("Dopamina", "DVA", 50, 10, "mcg/ml", "mcg/kg/min", 20, "planilha", marcas=("revivan",)),
    DrogaEmBomba("Fentanil", "SEDAÇÃO", 0.5, 10, "mcg/ml", "mcg/h", 200, "planilha",
                 marcas=("fentanest",), abreviacoes=("fentanila", "fenta")),
    DrogaEmBomba("Midazolam", "SEDAÇÃO", 50, 10, "mg/ml", "mg/kg/h", marcas=("dormonid",), abreviacoes=("mida",)),
    DrogaEmBomba("Propofol", "SEDAÇÃO", 200, 20, "mcg/ml", "mcg/kg/min", 67, "limite clínico de UTI (4 mg/kg/h)",
                 marcas=("diprivan", "propovan")),
    DrogaEmBomba("Cetamina", "SEDAÇÃO", 100, 2, "mg/ml", "mg/kg/h", 1, "planilha",
                 marcas=("ketalar",), abreviacoes=("ketamina",)),
    DrogaEmBomba("Dexmedetomidina", "SEDAÇÃO", 0.2, 2, "mcg/ml", "mcg/kg/h", 1.4, "planilha", marcas=("precedex",)),
    DrogaEmBomba("Morfina", "SEDAÇÃO", 10, 1, "mg/ml", "mg/h", marcas=("dimorf",)),
    DrogaEmBomba("Rocurônio", "BNM", 50, 5, "mcg/ml", "mcg/kg/min", 12, "planilha (bula vai até 16)",
                 marcas=("esmeron",)),
)  # fmt: skip


@dataclass(frozen=True)
class LinhaDaBomba:
    droga: DrogaEmBomba
    evolucao: str  # a sequência inteira: "Noradrenalina: 16 mg/250 ml (64 mcg/ml), 3 => 2 ml/h (0,05 => 0,03 …)"
    ficha: str  # só o que corre agora: "Hyponor 16 mg/250 ml · 2 ml/h · 0,03 mcg/kg/min"
    doses: list[float]
    avisos: list[str]

    @property
    def grupo(self) -> str:
        return self.droga.grupo


# ── droga ────────────────────────────────────────────────────────────────────


def achar(nome: str) -> DrogaEmBomba | None:
    procurado = _nome_para_comparar(nome)
    return next((droga for droga in TABELA if procurado in droga.nomes), None)


def drogas_mencionadas(texto: str) -> list[DrogaEmBomba]:
    palavras = _palavras(texto)
    return [droga for droga in TABELA if palavras.intersection(droga.nomes)]


# ── contas ───────────────────────────────────────────────────────────────────


def volume_final(droga: DrogaEmBomba, infusao: InfusaoContinua) -> float:
    """Diluente mais as ampolas, ou o volume final informado (0 = puro)."""
    das_ampolas = infusao.ampolas * (infusao.ml_por_ampola or droga.ml_por_ampola)
    if infusao.volume_final_ml is not None:
        return infusao.volume_final_ml or das_ampolas
    return das_ampolas + (infusao.diluente_ml or 0)


def concentracao(droga: DrogaEmBomba, infusao: InfusaoContinua) -> float:
    por_ml = _massa_da_bolsa(droga, infusao) / volume_final(droga, infusao)
    return por_ml * 1000 if droga.unidade_da_concentracao == "mcg/ml" else por_ml


def dose(droga: DrogaEmBomba, por_ml: float, ml_h: float, peso_kg: float | None = None) -> float | None:
    por_hora = por_ml * ml_h
    if droga.por_kg:
        if not peso_kg:
            return None
        por_hora /= peso_kg
    return por_hora / 60 if droga.unidade_da_dose.endswith("/min") else por_hora


def vazoes(ml_h: float | Serie) -> tuple[list[float], list[str]]:
    lidas = [ler_medida(celula) for celula in celulas_da_serie(_na_ordem_da_folha(ml_h))]
    sequencia: list[float] = []
    for vazao in lidas:
        if vazao is not None and sequencia[-1:] != [vazao]:
            sequencia.append(vazao)
    ilegiveis = lidas.count(None)
    return sequencia, [f"{ilegiveis} célula(s) de vazão ilegível(is), fora da sequência"] if ilegiveis else []


# ── linha da evolução e da ficha ─────────────────────────────────────────────


def linha_da_bomba(
    infusao: InfusaoContinua, peso_kg: float | None, ganhos: Sequence[ItemDeBalanco] = ()
) -> LinhaDaBomba | None:
    droga = achar(infusao.droga)
    if droga is None:
        return None
    por_ml = concentracao(droga, infusao)
    bolsa = _texto_da_bolsa(droga, infusao)
    evolucao = f"{droga.nome}: {bolsa} ({escrever_numero(por_ml)} {droga.unidade_da_concentracao})"
    ficha = f"{_nome_na_ficha(droga, infusao.droga)} {bolsa}"

    sequencia, avisos = _vazoes_da_bomba(droga, infusao, ganhos)
    if not sequencia:
        avisos.append(f"{droga.nome}: sem vazão na folha (nem `ml_h` nem série no balanço): dose não calculada")
        return LinhaDaBomba(droga, f"{evolucao}, sem vazão na folha", f"{ficha} · sem vazão na folha", [], avisos)
    evolucao += f", {_escrever_sequencia(sequencia, 1)} ml/h"
    ficha += f" · {_escrever_sequencia(sequencia[-1:], 1)} ml/h"

    exatas = [dose(droga, por_ml, vazao, peso_kg) for vazao in sequencia]
    casas = droga.casas_da_dose
    doses = [arredondar(exata, casas) for exata in exatas if exata is not None]
    if len(doses) < len(exatas):
        avisos.append(f"{droga.nome}: sem peso, dose por kg não calculada")
        return LinhaDaBomba(droga, evolucao, ficha, [], avisos)
    evolucao += f" ({_escrever_sequencia(doses, casas)} {droga.unidade_da_dose})"
    ficha += f" · {_escrever_sequencia(doses[-1:], casas)} {droga.unidade_da_dose}"
    return LinhaDaBomba(droga, evolucao, ficha, doses, avisos + _avisos_da_dose(droga, max(doses)))


def _vazoes_da_bomba(
    droga: DrogaEmBomba, infusao: InfusaoContinua, ganhos: Iterable[ItemDeBalanco]
) -> tuple[list[float], list[str]]:
    """Vale o `ml_h`; sem ele, a série do balanço. Os dois diferentes viram aviso."""
    do_balanco = _serie_do_balanco(droga, ganhos)
    fonte = do_balanco if infusao.ml_h is None else infusao.ml_h
    if fonte is None:
        return [], []
    sequencia, ilegiveis = vazoes(fonte)
    avisos = [f"{droga.nome}: {aviso}" for aviso in ilegiveis]
    na_folha = vazoes(do_balanco)[0] if do_balanco is not None else []
    if na_folha and na_folha != sequencia:
        avisos.append(
            f"{droga.nome}: `ml_h` ({_escrever_sequencia(sequencia, 1)} ml/h) diferente da série do balanço "
            f"({_escrever_sequencia(na_folha, 1)} ml/h): a dose saiu do `ml_h`, conferir"
        )
    return sequencia, avisos


def _avisos_da_dose(droga: DrogaEmBomba, maior: float) -> list[str]:
    escrita = f"{droga.nome} {escrever_numero(maior, casas_maximas=droga.casas_da_dose)} {droga.unidade_da_dose}"
    if droga.teto is not None and maior > droga.teto:
        teto = escrever_numero(droga.teto, casas_maximas=3)
        return [f"ALERTA: {escrita} acima do teto de {teto} ({droga.fonte_do_teto}): conferir diluição e vazão"]
    limite = droga.antes_do_teto
    if limite and maior > limite.acima_de:
        return [f"{'ALERTA: ' if limite.alerta else ''}{escrita}: {limite.motivo}"]
    return []


def _serie_do_balanco(droga: DrogaEmBomba, ganhos: Iterable[ItemDeBalanco]) -> Serie | None:
    """Série do primeiro ganho com o nome da droga: a célula em ml de cada hora é a vazão."""
    com_a_droga = (
        ganho.serie for ganho in ganhos if ganho.serie is not None and _palavras(ganho.nome).intersection(droga.nomes)
    )
    return next(com_a_droga, None)


def _massa_da_bolsa(droga: DrogaEmBomba, infusao: InfusaoContinua) -> float:
    return infusao.ampolas * (infusao.mg_por_ampola or droga.massa_por_ampola)


def _texto_da_bolsa(droga: DrogaEmBomba, infusao: InfusaoContinua) -> str:
    unidade = "UI" if droga.unidade_da_concentracao == "UI/ml" else "mg"
    volume = escrever_numero(volume_final(droga, infusao), casas_maximas=1)
    return f"{escrever_numero(_massa_da_bolsa(droga, infusao))} {unidade}/{volume} ml"


def _nome_na_ficha(droga: DrogaEmBomba, escrito: str) -> str:
    escrito = escrito.strip()
    return escrito[:1].upper() + escrito[1:] if _nome_para_comparar(escrito) in droga.marcas else droga.nome


def _escrever_sequencia(valores: Iterable[float], casas: int) -> str:
    return " => ".join(escrever_numero(valor, casas_maximas=casas) for valor in valores)


def _na_ordem_da_folha(ml_h: float | Serie) -> Serie:
    if isinstance(ml_h, dict):
        return dict(sorted(ml_h.items(), key=lambda leitura: _posicao_na_folha(leitura[0])))
    return ml_h if isinstance(ml_h, list) else [ml_h]


def _posicao_na_folha(chave: str) -> int:
    hora = hora_da_folha(chave)
    return len(ORDEM_DAS_HORAS_DA_FOLHA) if hora is None else ORDEM_DAS_HORAS_DA_FOLHA.index(hora)


def _nome_para_comparar(nome: str) -> str:
    return " ".join(sem_acento(nome).split())


def _palavras(texto: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", sem_acento(texto)))
