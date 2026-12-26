"""O que a ficha-cola de um leito mostra: as regras de cada coluna, sem nada de aparência.

- contexto_do_leito(leito, meta, calculado, ajuste): os valores das marcas `leito.…` do modelo do Word.
- AjusteDaFicha: as escolhas que fazem o leito caber em uma folha.

`leito` é sempre o do plantão preparado, com os dias contados. Trecho em negrito é `RichText` com estilo do modelo.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import zip_longest
from typing import Any

from docxtpl import RichText  # type: ignore[import-untyped]

from plantao.clinica.bombas_de_infusao import GRUPOS
from plantao.clinica.calcular_leito import CelulasDaGrade, LeitoCalculado
from plantao.clinica.funcao_renal_e_peso import DebitoUrinario, idade_e_sexo
from plantao.clinica.janela_da_folha import DIA_INTEIRO
from plantao.clinica.protetores_gastricos import IBP_OU_ANTI_H2
from plantao.clinica.rotulos_da_prescricao import (
    ACM,
    PROFILAXIA,
    ROTULOS_FORA_DOS_SISTEMAS,
    SN,
    SUSPENSOS,
    rotulo_padrao,
)
from plantao.clinica.sinais_vitais import ORDEM_VITAIS
from plantao.contrato_do_plantao import Ficha, Leito, Meta, NomeDoVital
from plantao.documentos.formato_do_papel import TAMANHO_DO_CORPO
from plantao.numeros_e_datas import ler_data

Linha = tuple[str, list[str]]  # rótulo e itens, como no JSON

# Estilos de letra do modelo, pelo identificador (sem espaço).
NEGRITO = "Destaque"
EM_CAIXA = "Emcaixa"

CAMPO_DA_HORA = "\thora  ________"  # à direita da faixa EXAME FÍSICO

HORARIO_DO_DIA_INTEIRO = "07 - 05 h"
PEDIDO_DE_DIA_INTEIRO = re.compile(r"\s*24\s*h(oras)?\s*", re.I)

EVACUACAO = "Evacuação"
ROTULO_CURTO = {"Resíduo gástrico": "Resíduo", "UF (CVVHDF)": "UF", "Débito SNG": "SNG"}  # a coluna é estreita
TEXTO_ENTRE_COLCHETES = re.compile(r"\[.+\]")

# A aferição de glicemia e a escala de correção não vão na ficha.
GLICEMIA_E_CORRECAO = re.compile(
    r"conforme\s+(o\s+)?(dx|dextro|hgt|glicemia)|\bG\s?50\s?%|glicose\s+50\s?%.*\bdx\b|dextrostix|\bhgt\b|"
    r"glicemia\s+capilar|\bdx\s+\d+\s*/\s*\d+\s*h",
    re.I,
)
# "=> 10-16-22-04" no fim do trecho: na ficha basta a frequência.
HORARIOS_DE_ADMINISTRACAO = re.compile(r"\s*=>\s*\d{1,2}(?::\d{2})?(?:\s*-\s*\d{1,2}(?::\d{2})?)*\s*(?=\*\*\s*$|$)")
NOME_DO_ITEM = re.compile(r"(.{2,28}?)(\s\(|\s\d|\s=>|:|$)(.*)")  # "Clexane (enoxaparina) 40 mg", "TEV: Clexane"
LINHAS_SEM_NOME_COMERCIAL = ("VM", "O2", "TRS")

SEMPRE_NA_COLUNA_3 = (ACM, SUSPENSOS)
TITULOS_DA_COLUNA_3 = {  # na ordem em que saem; outro rótulo de `ficha.lado_direito` vem depois, com o próprio nome
    SN: "SE NECESSÁRIO",
    ACM: "ACM  ·  a princípio suspenso",
    SUSPENSOS: "SUSPENSOS",
}


@dataclass(frozen=True)
class AjusteDaFicha:
    corpo: float = TAMANHO_DO_CORPO  # em pontos
    linhas_de_anotacao: int = 6
    exame_compacto: bool = False  # os mesmos campos com menos folga
    denso: bool = False  # menos ar entre as linhas
    sn_na_coluna_3: bool = False

    @property
    def linhas_de_intercorrencias(self) -> int:
        """Tantas quantas cabem ao lado dos quadros do exame, sem aumentar a faixa de baixo."""
        return 4 if self.exame_compacto else 6

    @property
    def letra_menor(self) -> str:
        """Estilo de letra um ponto abaixo do corpo do leito."""
        return self._no_tamanho("Menor")

    @property
    def letra_do_alerta(self) -> str:
        """Negrito em caixa, um ponto abaixo do corpo do leito."""
        return self._no_tamanho("Alertaemcaixa")

    def _no_tamanho(self, estilo: str) -> str:
        return estilo if self.corpo == TAMANHO_DO_CORPO else f"{estilo}({self.corpo:g})".replace(".", ",")


def contexto_do_leito(leito: Leito, meta: Meta, calculado: LeitoCalculado, ajuste: AjusteDaFicha) -> dict[str, Any]:
    ficha = leito.ficha
    controles, balanco = janelas_da_ficha(leito, meta, calculado)
    infusoes = linhas_das_infusoes(ficha, calculado)
    sistemas = profilaxia_com_lamg(ficha.sistemas)
    na_coluna_3 = _rotulos_da_coluna_3(ficha, ajuste)
    return {
        **_cabecalho(leito, meta, calculado, ajuste.letra_menor),
        "janela_dos_controles": controles,
        "vitais": _vitais(calculado.celulas, ajuste.letra_do_alerta),
        "janela_do_balanco": balanco,
        "balanco": _linhas_do_balanco(calculado.celulas, calculado.debito, ajuste.letra_do_alerta),
        "titulo_do_laboratorio": "LABORATÓRIO" if ficha.lab_titulo is None else ficha.lab_titulo,
        "laboratorio": _laboratorio(ficha, calculado),
        "data_da_prescricao": meta.data_prescricao,
        "infusoes": _para_o_modelo(linha for linha in infusoes if rotulo_padrao(linha[0]) not in na_coluna_3),
        "sistemas": _para_o_modelo(linha for linha in sistemas if rotulo_padrao(linha[0]) not in na_coluna_3),
        "pendencias": [_com_negrito(item) for item in ficha.vigiar],
        "blocos_da_coluna_3": _blocos_da_coluna_3([*infusoes, *sistemas], na_coluna_3),
        "exames": [_com_negrito(item) for item in ficha.exames],
        "linhas_de_anotacao": ajuste.linhas_de_anotacao,
        "campo_da_hora": RichText(CAMPO_DA_HORA, style=ajuste.letra_menor),
        "exame_compacto": ajuste.exame_compacto,
        "linhas_de_intercorrencias": ajuste.linhas_de_intercorrencias,
    }


# ── cabeçalho ────────────────────────────────────────────────────────────────


def _cabecalho(leito: Leito, meta: Meta, calculado: LeitoCalculado, letra_menor: str) -> dict[str, Any]:
    idade, sexo = idade_e_sexo_por_extenso(leito.idade_sexo)
    peso, altura = calculado.peso_altura
    alergia = (leito.ficha.alergia or leito.alergia or "").strip()
    tem_alergia = alergia.lower() not in ("", "nega")
    return {
        "leito": leito.leito,
        "nome": leito.nome.title().replace(" Da ", " da ").replace(" De ", " de "),
        "dia_uti": (leito.dia_uti or "?").split(" (")[0],
        "idade": idade,
        "sexo": sexo,
        "peso": peso,
        "altura": altura,
        "hd": _com_negrito(leito.ficha.hd or leito.hd or "", letra_menor),
        "dispositivos": _com_negrito(leito.ficha.disp or leito.dispositivos or "", letra_menor),
        "tem_alergia": tem_alergia,
        "alergia": alergia.upper() if tem_alergia else alergia.lower(),
        "turno": meta.turno.capitalize(),
        "data": meta.data,
    }


def idade_e_sexo_por_extenso(texto: str) -> tuple[str, str]:
    """ "90F" vira ("90 anos", "feminino"); o que não se lê sai como foi escrito, com sexo "?"."""
    idade, sexo = idade_e_sexo(texto)
    if idade is None:
        return texto.strip() or "?", "?"
    return f"{idade} anos", "masculino" if sexo == "M" else "feminino"


# ── controles, balanço e laboratório ─────────────────────────────────────────


def janelas_da_ficha(leito: Leito, meta: Meta, calculado: LeitoCalculado) -> tuple[str, str]:
    """Janela dos CONTROLES e do BALANÇO.

    A janela escrita na ficha vale, menos quando a folha não cobriu as 24 h pedidas: aí vale a janela real. Sem
    nenhum sinal vital, o título dos controles traz só a data.
    """
    ficha, data = leito.ficha, ler_data(meta.data)
    dia = f"{data:%d/%m}" if data else ""
    pedida = leito.janela or meta.janela or DIA_INTEIRO
    if not any(nome in leito.vitais for nome in ORDEM_VITAIS):
        controles, escrita = dia, None
    else:
        controles, escrita = calculado.janela, ficha.janela_controles
        if controles == DIA_INTEIRO:
            controles = f"{dia}  ·  {HORARIO_DO_DIA_INTEIRO}" if dia else HORARIO_DO_DIA_INTEIRO
    balanco = HORARIO_DO_DIA_INTEIRO if calculado.janela_balanco == DIA_INTEIRO else calculado.janela_balanco
    folha_incompleta = {calculado.janela, calculado.janela_balanco} != {DIA_INTEIRO}
    if folha_incompleta and PEDIDO_DE_DIA_INTEIRO.fullmatch(pedida):
        return controles, balanco
    return escrita or controles, ficha.janela_balanco or balanco


def _vitais(celulas: CelulasDaGrade, letra_do_alerta: str) -> dict[NomeDoVital, dict[str, Any]]:
    """As oito células da grade; o vital que não veio na folha fica em branco, sem o nome."""
    grade: dict[NomeDoVital, dict[str, Any]] = {}
    for nome in ORDEM_VITAIS:
        vital = celulas.vitais.get(nome)
        if vital is None:
            grade[nome] = {"rotulo": "", "valor": RichText(), "alerta": RichText()}
            continue
        valor = vital.valor + (" %" if nome == "SpO2" else "")
        flags = "  ".join(flag.replace(" ", "") for flag in vital.flags)
        grade[nome] = {
            "rotulo": nome,
            "valor": RichText(valor, style=NEGRITO if flags else None),
            "alerta": RichText(flags, style=letra_do_alerta),
        }
    return grade


def _linhas_do_balanco(
    celulas: CelulasDaGrade, debito: DebitoUrinario | None, letra_do_alerta: str
) -> list[dict[str, Any]]:
    """Perdas e BH em pares; o débito urinário e a evacuação em linha larga."""
    volumes = [
        (ROTULO_CURTO.get(nome, nome), _volume(nome, valor)) for nome, valor in celulas.balanco if nome != EVACUACAO
    ]
    linhas: list[dict[str, Any]] = [
        {"larga": False, "rotulo": rotulo, "valor": valor, "rotulo_2": rotulo_2, "valor_2": valor_2}
        for (rotulo, valor), (rotulo_2, valor_2) in zip_longest(volumes[::2], volumes[1::2], fillvalue=("", RichText()))
    ]
    if debito:
        texto = RichText(debito.texto)
        if debito.kdigo:
            texto.add("   ")
            texto.add(f"KDIGO {debito.kdigo}", style=letra_do_alerta)
        linhas.append({"larga": True, "rotulo": "Débito", "valor": texto})
    for valor in [valor for nome, valor in celulas.balanco if nome == EVACUACAO]:
        limpo = valor if TEXTO_ENTRE_COLCHETES.search(valor) else valor.replace(" ml", "")
        linhas.append({"larga": True, "rotulo": "Evac.", "valor": RichText(limpo)})
    return linhas


def _volume(nome: str, valor: str) -> RichText:
    return RichText(valor, style=EM_CAIXA if nome == "BH" else None)


def _laboratorio(ficha: Ficha, calculado: LeitoCalculado) -> list[RichText]:
    linhas = [linha.replace(" | ", "   |   ") for linha in ficha.lab]
    if calculado.clcr is not None:
        linhas.append(f"ClCr {calculado.clcr} ml/min (Cockcroft-Gault)")
    return [_com_negrito(linha) for linha in linhas]


# ── prescrição ───────────────────────────────────────────────────────────────


def linhas_das_infusoes(ficha: Ficha, calculado: LeitoCalculado) -> list[Linha]:
    """INFUSÕES E TERAPIAS: as bombas calculadas no topo, com a droga escrita à mão no mesmo rótulo depois delas; o
    volume corrente alvo vai na linha da VM."""
    escritas = [(rotulo, list(itens)) for rotulo, itens in ficha.infusoes]
    linhas: list[Linha] = []
    if calculado.infusoes:
        for grupo in GRUPOS:
            itens = [bomba.ficha for bomba in calculado.infusoes if bomba.grupo == grupo]
            itens += [item for rotulo, seus in escritas if rotulo_padrao(rotulo) == grupo for item in seus]
            if itens:
                linhas.append((grupo, itens))
        escritas = [linha for linha in escritas if rotulo_padrao(linha[0]) not in GRUPOS]
    linhas += escritas
    if calculado.vc and calculado.pp:
        minimo, maximo = calculado.vc
        alvo = f"VC 6 - 8 ml/kg (PP {round(calculado.pp)} kg): {minimo} - {maximo} ml"
        da_vm = next((itens for rotulo, itens in linhas if rotulo_padrao(rotulo) == "VM"), None)
        if da_vm is None:
            linhas.append(("VM", [alvo]))
        else:
            da_vm.append(alvo)
    return linhas


def profilaxia_com_lamg(sistemas: Sequence[Linha]) -> list[Linha]:
    """PROFILAXIA é TEV + LAMG: o IBP ou anti-H2 escrito em outro sistema vai para lá.

    SN, ACM e SUSPENSOS não são sistemas: ficam como vieram, e a PROFILAXIA criada entra antes deles.
    """
    linhas: list[Linha] = []
    movidos: list[str] = []
    for rotulo, itens in sistemas:
        if rotulo_padrao(rotulo) == PROFILAXIA or _fora_dos_sistemas(rotulo):
            linhas.append((rotulo, list(itens)))
            continue
        movidos += [item for item in itens if IBP_OU_ANTI_H2.search(item)]
        if ficam := [item for item in itens if not IBP_OU_ANTI_H2.search(item)]:
            linhas.append((rotulo, ficam))
    if not movidos:
        return linhas
    profilaxia = next((itens for rotulo, itens in linhas if rotulo_padrao(rotulo) == PROFILAXIA), None)
    if profilaxia is None:
        fim = next((i for i, (rotulo, _) in enumerate(linhas) if _fora_dos_sistemas(rotulo)), len(linhas))
        linhas.insert(fim, (PROFILAXIA, movidos))
    else:
        profilaxia += movidos
    return linhas


def sem_glicemia(linhas: Iterable[Linha]) -> list[Linha]:
    """Sem os trechos de aferição e de escala de correção; o rótulo que fica vazio some."""
    limpas = []
    for rotulo, itens in linhas:
        trechos_que_ficam = [
            [trecho for trecho in item.split(" · ") if not GLICEMIA_E_CORRECAO.search(trecho.replace("**", ""))]
            for item in itens
        ]
        if itens_que_ficam := [" · ".join(trechos) for trechos in trechos_que_ficam if trechos]:
            limpas.append((rotulo, itens_que_ficam))
    return limpas


def sem_horarios(linhas: Iterable[Linha]) -> list[Linha]:
    def limpar(item: str) -> str:
        return " · ".join(HORARIOS_DE_ADMINISTRACAO.sub("", trecho) for trecho in item.split(" · "))

    return [(rotulo, [limpar(item) for item in itens]) for rotulo, itens in linhas]


def _rotulos_da_coluna_3(ficha: Ficha, ajuste: AjusteDaFicha) -> tuple[str, ...]:
    """ACM e SUSPENSOS vão sempre; os outros são os de `ficha.lado_direito` ou, sem ele, o SN quando o ajuste pede."""
    if ficha.lado_direito is not None:
        return (*map(rotulo_padrao, ficha.lado_direito), *SEMPRE_NA_COLUNA_3)
    return (*([SN] if ajuste.sn_na_coluna_3 else []), *SEMPRE_NA_COLUNA_3)


def _blocos_da_coluna_3(prescricao: Sequence[Linha], na_coluna_3: Sequence[str]) -> list[dict[str, Any]]:
    itens_do_bloco: dict[str, list[str]] = {}
    for escrito, itens in sem_horarios(sem_glicemia(prescricao)):
        rotulo = rotulo_padrao(escrito)
        if rotulo in na_coluna_3:
            itens_do_bloco.setdefault(rotulo, []).extend(itens)
    em_ordem = dict.fromkeys([*TITULOS_DA_COLUNA_3, *itens_do_bloco])
    return [
        {
            "titulo": TITULOS_DA_COLUNA_3.get(rotulo, rotulo),
            "itens": [_item_da_prescricao(rotulo, item) for item in itens_do_bloco[rotulo]],
        }
        for rotulo in em_ordem
        if rotulo in itens_do_bloco
    ]


def _fora_dos_sistemas(rotulo: str) -> bool:
    return rotulo_padrao(rotulo) in ROTULOS_FORA_DOS_SISTEMAS


# ── negrito ──────────────────────────────────────────────────────────────────


def _para_o_modelo(linhas: Iterable[Linha]) -> list[dict[str, Any]]:
    return [
        {"rotulo": rotulo, "itens": [_item_da_prescricao(rotulo, item) for item in itens]}
        for rotulo, itens in sem_horarios(sem_glicemia(linhas))
    ]


def _item_da_prescricao(rotulo: str, item: str) -> RichText:
    return _com_negrito(item) if rotulo in LINHAS_SEM_NOME_COMERCIAL else _com_nome_em_negrito(item)


def _com_negrito(texto: str, estilo: str | None = None) -> RichText:
    """O trecho entre ** sai em negrito."""
    rico = RichText()
    for i, trecho in enumerate(texto.split("**")):
        if trecho:
            rico.add(trecho, style=estilo, bold=i % 2 == 1)
    return rico


def _com_nome_em_negrito(item: str) -> RichText:
    """O nome da droga, ou o rótulo antes dos dois-pontos, em negrito; item já marcado com ** fica como veio."""
    if "**" in item:
        return _com_negrito(item)
    rico = RichText()
    for i, trecho in enumerate(item.split(" · ")):
        if i:
            rico.add("  ·  ")
        nome = None if re.match(r"\d", trecho) else NOME_DO_ITEM.fullmatch(trecho)
        if nome:
            rico.add(nome[1], style=NEGRITO)
            rico.add(nome[2] + nome[3])
        else:
            rico.add(trecho)
    return rico
