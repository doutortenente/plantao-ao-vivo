"""As contas de um leito juntas e os dias de ATB e de UTI do plantão inteiro. O texto é de evolucao/.

- calcular_leito(leito, meta): LeitoCalculado, com vitais, balanço, janelas, peso, débito urinário, ClCr, bombas, as
  `celulas` da grade da ficha-cola e os `avisos` (os alertas da prescrição primeiro).
- preparar_plantao(plantao): (cópia do plantão com os dias contados, avisos da contagem). O plantão recebido não muda.
  Preparar de novo devolve o mesmo plantão com os mesmos avisos; para recontar com outra data, parta do plantão cru.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

from pydantic import PrivateAttr

from plantao.clinica.alertas_da_prescricao import checar
from plantao.clinica.avisos import Aviso, aviso_do_leito
from plantao.clinica.balanco_hidrico import (
    Balanco,
    calcular_balanco,
    conferir_rodape,
    escrever_bh,
    texto_da_evacuacao,
)
from plantao.clinica.bombas_de_infusao import GRUPOS, LinhaDaBomba, linha_da_bomba
from plantao.clinica.celulas_da_folha import escrever_medida
from plantao.clinica.dias_de_tratamento import conferir_dias_soltos, contar_dias_de_atb, dia_de_uti
from plantao.clinica.funcao_renal_e_peso import (
    DebitoUrinario,
    Medidas,
    clearance_de_creatinina,
    creatinina,
    debito_urinario,
    em_terapia_renal_substitutiva,
    idade_e_sexo,
    imc,
    medidas,
    peso_predito,
    volume_corrente_alvo,
)
from plantao.clinica.janela_da_folha import janela_do_balanco, janela_efetiva
from plantao.clinica.linhas_do_laboratorio import limpar_linha
from plantao.clinica.rotulos_da_prescricao import SUSPENSOS, rotulo_padrao
from plantao.clinica.sinais_vitais import ORDEM_VITAIS, ResumoDoVital, em_ventilacao_mecanica, resumir_vital
from plantao.contrato_do_plantao import Ficha, Leito, Meta, NomeDoVital, Plantao
from plantao.numeros_e_datas import ler_data

IMC_DE_OBESIDADE = 30


# ── contas do leito ──────────────────────────────────────────────────────────


@dataclass(frozen=True)
class CelulaDoVital:
    valor: str  # "132 - 88", sem unidade
    flags: list[str]  # "1x < 90", sem colchete


@dataclass(frozen=True)
class CelulasDaGrade:
    """Células da grade da ficha-cola. Dieta, suporte de O2, `outros_balanco`, peso, débito e bombas não entram."""

    vitais: dict[NomeDoVital, CelulaDoVital]
    balanco: list[tuple[str, str]]  # evacuação, diurese, cada outra perda e o BH, com unidade


@dataclass(frozen=True)
class LeitoCalculado:
    vitais: list[ResumoDoVital]
    balanco: Balanco
    tem_balanco: bool  # a folha traz algum ganho ou perda
    itens_do_balanco: list[tuple[str, str]]  # evacuação, diurese e cada outra perda, sem o BH
    janela: str
    janela_balanco: str
    peso: Medidas | None  # None sem peso legível, mesmo com altura
    peso_altura: tuple[str, str]  # ("70 kg", "?"), para o cabeçalho da ficha-cola
    pp: float | None  # peso predito, em kg
    vc: tuple[int, int] | None  # volume corrente alvo em ml, só em VM
    debito: DebitoUrinario | None
    clcr: int | None  # Cockcroft-Gault, em ml/min
    infusoes: list[LinhaDaBomba]  # na ordem DVA, SEDAÇÃO, BNM
    avisos: list[str]

    @property
    def celulas(self) -> CelulasDaGrade:
        bh = [("BH", escrever_bh(self.balanco.bh, sinal_colado=True))] if self.tem_balanco else []
        return CelulasDaGrade(
            vitais={
                vital.nome: CelulaDoVital(vital.valor, [flag[1:-1] for flag in vital.flags]) for vital in self.vitais
            },
            balanco=[(nome, valor.strip()) for nome, valor in self.itens_do_balanco] + bh,
        )


def calcular_leito(leito: Leito, meta: Meta) -> LeitoCalculado:
    janela, avisos_da_janela = janela_efetiva(leito, meta)
    vitais = [resumir_vital(nome, leito.vitais[nome]) for nome in ORDEM_VITAIS if nome in leito.vitais]
    pp, vc, avisos_do_peso = _peso_predito_e_vc(leito)
    balanco = calcular_balanco(leito.ganhos, leito.perdas)
    debito, avisos_do_debito = (
        debito_urinario(balanco.diurese_ml, leito, meta, janela) if balanco.tem_diurese else (None, [])
    )
    infusoes, avisos_das_bombas = _bombas(leito)
    clcr, avisos_do_clcr = _clearance(leito)
    medido = medidas(leito)
    return LeitoCalculado(
        vitais=vitais,
        balanco=balanco,
        tem_balanco=bool(leito.ganhos or leito.perdas),
        itens_do_balanco=_itens_do_balanco(leito, balanco),
        janela=janela,
        janela_balanco=janela_do_balanco(leito, meta, janela),
        peso=None if medido.peso_kg is None else medido,
        peso_altura=(_com_unidade(medido.peso_kg, "kg"), _com_unidade(medido.altura_cm, "cm")),
        pp=pp,
        vc=vc,
        debito=debito,
        clcr=clcr,
        infusoes=infusoes,
        avisos=[
            *checar(leito),
            *leito.avisos,
            *avisos_da_janela,
            *(aviso for vital in vitais for aviso in vital.avisos),
            *avisos_do_peso,
            *balanco.avisos,
            *conferir_rodape(balanco, leito.conferencia_enfermagem),
            *avisos_do_debito,
            *avisos_das_bombas,
            *avisos_do_clcr,
        ],
    )


def _com_unidade(medida: float | None, unidade: str) -> str:
    return "?" if medida is None else f"{escrever_medida(medida)} {unidade}"


def _itens_do_balanco(leito: Leito, balanco: Balanco) -> list[tuple[str, str]]:
    itens = []
    if leito.evacuacao or balanco.evacuacao_ml:
        itens.append(("Evacuação", texto_da_evacuacao(leito.evacuacao, balanco.evacuacao_ml)))
    if balanco.tem_diurese:
        itens.append(("Diurese", f"{escrever_medida(balanco.diurese_ml)} ml"))
    return itens + [(perda.nome, f"{escrever_medida(perda.ml)} ml") for perda in balanco.outras_perdas]


def _peso_predito_e_vc(leito: Leito) -> tuple[float | None, tuple[int, int] | None, list[str]]:
    medido = medidas(leito)
    if medido.peso_kg is None:
        return None, None, []
    _, sexo = idade_e_sexo(leito.idade_sexo)
    em_vm = em_ventilacao_mecanica(leito.sup_o2)
    avisos = []
    if sexo is None:
        avisos.append('`idade_sexo` fora do formato "90F": peso predito e ClCr não calculados')
    if medido.altura_cm is None and em_vm:
        avisos.append("em VM sem `altura_cm`: peso predito e VC alvo (6 - 8 ml/kg) não calculados")
    if sexo is None or medido.altura_cm is None:
        return None, None, avisos
    pp = peso_predito(sexo, medido.altura_cm)
    return pp, volume_corrente_alvo(pp) if em_vm else None, avisos


def _bombas(leito: Leito) -> tuple[list[LinhaDaBomba], list[str]]:
    linhas, avisos = [], []
    for infusao in leito.infusoes_continuas:
        linha = linha_da_bomba(infusao, medidas(leito).peso_kg, leito.ganhos)
        if linha is None:
            avisos.append(
                f'`infusoes_continuas`: "{infusao.droga}" fora da tabela das calculadoras: dose não calculada '
                "(deixe a droga na linha manual da ficha)"
            )
            continue
        linhas.append(linha)
        avisos += linha.avisos
    return sorted(linhas, key=lambda linha: GRUPOS.index(linha.grupo)), avisos


def _clearance(leito: Leito) -> tuple[int | None, list[str]]:
    medido = medidas(leito)
    idade, sexo = idade_e_sexo(leito.idade_sexo)
    atual, anterior = creatinina(limpar_linha(linha) for linha in leito.laboratorio)
    if not (medido.peso_kg and idade and sexo and atual):
        return None, []
    if em_terapia_renal_substitutiva(leito):
        return None, [
            "em TRS: ClCr por Cockcroft-Gault não calculado (não serve para ajustar dose; vale a modalidade de TRS)"
        ]
    avisos = []
    if anterior and atual > anterior:
        avisos.append(
            f"ClCr por Cockcroft-Gault com creatinina em ascensão ({escrever_medida(anterior)} => "
            f"{escrever_medida(atual)}): superestima a função renal"
        )
    if medido.altura_cm and (indice := imc(medido.peso_kg, medido.altura_cm)) >= IMC_DE_OBESIDADE:
        avisos.append(
            f"IMC {round(indice)}: o ClCr por Cockcroft-Gault com o peso real superestima a função renal "
            "(considerar o peso ajustado)"
        )
    return round(clearance_de_creatinina(idade, sexo, medido.peso_kg, atual)), avisos


# ── dias de ATB e de UTI ─────────────────────────────────────────────────────


class PlantaoPreparado(Plantao):
    """Plantão com os dias já contados. Guarda os avisos da contagem, que não sairiam de novo do texto corrigido.

    O atributo é privado para os avisos não entrarem no JSON gravado.
    """

    _avisos_dos_dias: tuple[Aviso, ...] = PrivateAttr(default=())


def preparar_plantao(plantao: Plantao) -> tuple[Plantao, list[Aviso]]:
    if isinstance(plantao, PlantaoPreparado):
        return plantao, list(plantao._avisos_dos_dias)
    data = ler_data(plantao.meta.data)
    avisos = []
    if data is None:
        texto = f'meta.data "{plantao.meta.data}" fora do formato dd/mm/aaaa: dias de ATB e de UTI não calculados'
        avisos.append(Aviso(None, texto))
    leitos = []
    for leito in plantao.leitos:
        contado, avisos_do_leito = _contar_dias_do_leito(leito, data)
        leitos.append(contado)
        avisos += [aviso_do_leito(leito.leito, texto) for texto in avisos_do_leito]
    preparado = PlantaoPreparado(meta=plantao.meta.model_copy(), leitos=leitos)
    preparado._avisos_dos_dias = tuple(dict.fromkeys(avisos))
    return preparado, list(preparado._avisos_dos_dias)


@dataclass
class _ContadorDeAtb:
    """Conta o D em cada campo de texto do leito e, no fim, confere os "(Dn)" sem data contra o que foi contado."""

    data: date | None
    avisos: list[str] = field(default_factory=list)
    dias_por_droga: dict[str, int] = field(default_factory=dict)
    contados: list[tuple[str, str]] = field(default_factory=list)  # (campo, texto já contado)

    def contar(self, campo: str, textos: Sequence[str]) -> list[str]:
        contagens = [contar_dias_de_atb(texto, self.data) for texto in textos]
        onde = " (ficha)" if campo.startswith("ficha.") else ""
        for contagem in contagens:
            self.avisos += [aviso + onde for aviso in contagem.avisos]
            self.dias_por_droga |= contagem.dias_por_droga
            self.contados.append((campo, contagem.texto))
        return [contagem.texto for contagem in contagens]

    def conferir_soltos(self) -> list[str]:
        return [
            aviso for campo, texto in self.contados for aviso in conferir_dias_soltos(texto, campo, self.dias_por_droga)
        ]


def _contar_dias_do_leito(leito: Leito, data: date | None) -> tuple[Leito, list[str]]:
    dia_uti, avisos_da_uti = dia_de_uti(leito.dia_uti, leito.admissao_uti, data)
    contador = _ContadorDeAtb(data)
    contado = leito.model_copy(
        deep=True,
        update={
            "dia_uti": dia_uti,
            "terapias": contador.contar("terapias", leito.terapias),
            "conduta": contador.contar("conduta", leito.conduta),
            "evolucao": contador.contar("evolucao", leito.evolucao),
            "impressao": contador.contar("impressao", leito.impressao),
            "ficha": _contar_dias_da_ficha(leito.ficha, contador),
        },
    )
    return contado, avisos_da_uti + contador.avisos + contador.conferir_soltos()


def _contar_dias_da_ficha(ficha: Ficha, contador: _ContadorDeAtb) -> Ficha:
    def contar_linhas(campo: str, linhas: list[tuple[str, list[str]]]) -> list[tuple[str, list[str]]]:
        return [
            # o D final de um ATB suspenso fica como foi escrito
            (rotulo, list(itens) if rotulo_padrao(rotulo) == SUSPENSOS else contador.contar(campo, itens))
            for rotulo, itens in linhas
        ]

    return ficha.model_copy(
        deep=True,
        update={
            "infusoes": contar_linhas("ficha.infusoes", ficha.infusoes),
            "sistemas": contar_linhas("ficha.sistemas", ficha.sistemas),
            "vigiar": contador.contar("ficha.vigiar", ficha.vigiar),
            "exames": contador.contar("ficha.exames", ficha.exames),
        },
    )
