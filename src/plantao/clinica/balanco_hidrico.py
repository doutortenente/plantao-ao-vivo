"""Balanço hídrico: soma das células da folha, nunca o rodapé escrito à mão.

- calcular_balanco(ganhos, perdas): recebe as listas de ItemDeBalanco; devolve Balanco, com os totais, o `bh`, os itens
  somados, `diurese_ml`, `tem_diurese`, `evacuacao_ml`, `outras_perdas` e os `avisos`.
- conferir_rodape(balanco, conferencia_enfermagem): devolve um aviso por total da folha que não bate (0,5 ml).
- classificar_item(nome): "ganho", "perda" ou None (fora do dicionário).
- texto_da_evacuacao(evacuacao, ml): "2x, 100 ml"; vazio quando não há o que escrever.
- escrever_bh(bh): "+ 400 ml" (evolução); com `sinal_colado=True`, "+400 ml" (grade da ficha).
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Literal

from plantao.clinica.celulas_da_folha import celulas_da_serie, escrever_medida, ler_ml
from plantao.contrato_do_plantao import ConferenciaDaEnfermagem, ItemDeBalanco

Categoria = Literal["ganho", "perda"]

# Radical curto (até 3 letras) só casa com palavra inteira, para "ev" não engolir "evacuação".
RADICAIS_DE_GANHO = (
    "dieta", "nutren", "diamax", "proline", "nutri", "tne", "npt", "enteral", "parenteral", "agua", "água", "hidrat",
    "soro", "sf", "sg", "ringer", "ev", "endovenoso", "bomba", "bic", "dil", "diluic", "diluiç", "medicac", "medicaç",
    "hemocomp", "ch", "plasma", "albumina", "ingesta", "vo", "reposic", "reposiç", "infus", "sedac", "sedaç",
    "noradren", "nora", "propofol", "fentanil", "fenta", "precedex", "midazol", "hemac", "hemác", "plaquet", "crioprec",
    "adrenal", "vasopress", "dobuta", "dexmedet", "bicarb", "glicose", "atb", "antibiot",
)  # fmt: skip
RADICAIS_DE_PERDA = (
    "diurese", "diur", "urin", "svd", "sog", "sng", "gastric", "residuo", "resíduo", "dreno", "penrose", "torax",
    "tórax", "evacuac", "evacuaç", "fezes", "fistula", "fístula", "vomito", "vômito", "emese", "aspirado",
    "sangramento", "uf", "drenag", "hemovac", "colostom", "ileostom", "cvvhdf", "hemodiafil", "ultrafiltr", "hemodial",
    "dialise", "diálise",
)  # fmt: skip
CATEGORIA_DO_RADICAL: dict[str, Categoria] = {
    **dict.fromkeys(RADICAIS_DE_GANHO, "ganho"),
    **dict.fromkeys(RADICAIS_DE_PERDA, "perda"),
}
DIURESE = re.compile(r"diur|urin|svd", re.I)
EVACUACAO = re.compile(r"evacua|fezes", re.I)
TOLERANCIA_DO_RODAPE_ML = 0.5


@dataclass(frozen=True)
class ItemSomado:
    nome: str
    ml: float


@dataclass(frozen=True)
class Balanco:
    ganhos: list[ItemSomado] = field(default_factory=list)
    perdas: list[ItemSomado] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    @property
    def total_de_ganhos(self) -> float:
        return _somar(self.ganhos)

    @property
    def total_de_perdas(self) -> float:
        return _somar(self.perdas)

    @property
    def bh(self) -> float:
        return self.total_de_ganhos - self.total_de_perdas

    @property
    def tem_diurese(self) -> bool:
        """Há item de diurese na folha, mesmo que some 0 ml."""
        return any(DIURESE.search(perda.nome) for perda in self.perdas)

    @property
    def diurese_ml(self) -> float:
        return _somar(perda for perda in self.perdas if DIURESE.search(perda.nome))

    @property
    def evacuacao_ml(self) -> float:
        return _somar(perda for perda in self.perdas if EVACUACAO.search(perda.nome))

    @property
    def outras_perdas(self) -> list[ItemSomado]:
        """Tudo o que não é diurese nem evacuação, com a inicial maiúscula."""
        return [
            ItemSomado(perda.nome[:1].upper() + perda.nome[1:], perda.ml)
            for perda in self.perdas
            if not DIURESE.search(perda.nome) and not EVACUACAO.search(perda.nome)
        ]


def classificar_item(nome: str) -> Categoria | None:
    """Categoria do radical mais longo que casar com o nome."""
    minusculo = nome.strip().lower()
    palavras = re.findall(r"[a-zà-ú0-9]+", minusculo)
    achados = [radical for radical in CATEGORIA_DO_RADICAL if radical in (palavras if len(radical) <= 3 else minusculo)]
    return CATEGORIA_DO_RADICAL[max(achados, key=len)] if achados else None


def calcular_balanco(ganhos: Iterable[ItemDeBalanco], perdas: Iterable[ItemDeBalanco]) -> Balanco:
    """Item lançado do lado errado é corrigido; item fora do dicionário ou sem volume fica fora. Os dois avisam."""
    balanco = Balanco()
    for item in ganhos:
        _somar_item(balanco, item, "ganho")
    for item in perdas:
        _somar_item(balanco, item, "perda")
    return balanco


def conferir_rodape(balanco: Balanco, conferencia: ConferenciaDaEnfermagem | None) -> list[str]:
    if conferencia is None:
        return []
    avisos = []
    for rotulo, somado, na_folha in (
        ("Ganhos", balanco.total_de_ganhos, conferencia.ganhos),
        ("Perdas", balanco.total_de_perdas, conferencia.perdas),
        ("Diurese", balanco.diurese_ml, conferencia.diurese),
        ("BH", balanco.bh, conferencia.bh),
    ):
        if na_folha is None:
            continue
        lido = ler_ml(na_folha)
        if lido is None:
            avisos.append(f'CONFERÊNCIA — {rotulo}: rodapé ilegível ("{na_folha}"), não conferido')
        elif abs(somado - lido) > TOLERANCIA_DO_RODAPE_ML:
            avisos.append(
                f"CONFERÊNCIA — {rotulo}: folha diz {escrever_medida(lido)}, células somam {escrever_medida(somado)}"
            )
    return avisos


def texto_da_evacuacao(evacuacao: str | None, evacuacao_ml: float) -> str:
    volume = f"{escrever_medida(evacuacao_ml)} ml" if evacuacao_ml else ""
    return ", ".join(parte for parte in (evacuacao, volume) if parte)


def escrever_bh(bh: float, *, sinal_colado: bool = False) -> str:
    return f"{'+' if bh >= 0 else '-'}{'' if sinal_colado else ' '}{escrever_medida(abs(bh))} ml"


def _somar(itens: Iterable[ItemSomado]) -> float:
    total = 0.0
    for item in itens:  # soma simples: sum() compensa o erro do float e mudaria a última casa do total
        total += item.ml
    return total


def _somar_item(balanco: Balanco, item: ItemDeBalanco, lado: Categoria) -> None:
    ml = _volume(item, balanco.avisos)
    if ml is None:
        return
    categoria = classificar_item(item.nome)
    if categoria is None:
        balanco.avisos.append(f"'{item.nome}' fora do dicionário — NÃO somado")
        return
    if categoria != lado:
        balanco.avisos.append(f"RECLASSIFICADO: '{item.nome}' veio como {lado}, é {categoria} — corrigido")
    (balanco.ganhos if categoria == "ganho" else balanco.perdas).append(ItemSomado(item.nome, ml))


def _volume(item: ItemDeBalanco, avisos: list[str]) -> float | None:
    if item.serie is None:
        ml = ler_ml(item.ml)
        if ml is None:
            avisos.append(f"'{item.nome}' sem volume legível — fora da conta")
        return ml
    volumes = [ler_ml(celula) for celula in celulas_da_serie(item.serie)]
    if ilegiveis := volumes.count(None):
        avisos.append(f"'{item.nome}': {ilegiveis} célula(s) ilegível(is) — soma pode estar subestimada")
    return sum((ml for ml in volumes if ml is not None), 0.0)
